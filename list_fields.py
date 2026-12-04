"""Print field metadata from the template packet of an XFA PDF."""

import argparse
import json
import sys
from pathlib import Path
from xml.etree import ElementTree

from pypdf import PdfReader
from pypdf.errors import DependencyError, PyPdfError
from pypdf.generic import ArrayObject, DictionaryObject, StreamObject


CONTROLS = {
    "barcode", "button", "checkButton", "choiceList", "dateTimeEdit", "defaultUi",
    "imageEdit", "numericEdit", "passwordEdit", "signature", "textEdit",
}
CONTAINERS = {
    "subform", "subformSet", "area", "exclGroup", "pageSet", "pageArea", "contentArea",
}


def read_template(reader):
    catalog = reader.root_object
    if "/AcroForm" not in catalog:
        raise ValueError("This PDF has no XFA form.")
    form = catalog["/AcroForm"]
    if not isinstance(form, DictionaryObject) or "/XFA" not in form:
        raise ValueError("This PDF has no XFA form.")
    packets = form["/XFA"]
    if not isinstance(packets, ArrayObject):
        raise ValueError("Expected an XFA packet array. Single-stream XFA is unsupported.")
    if len(packets) % 2:
        raise ValueError("Incomplete name/stream pair in the XFA packet array.")
    for index in range(0, len(packets), 2):
        if packets[index].get_object() == "template":
            stream = packets[index + 1].get_object()
            if not isinstance(stream, StreamObject):
                raise ValueError("The template entry is not a PDF stream.")
            return ElementTree.fromstring(stream.get_data())
    raise ValueError("The XFA packet array has no template packet.")


def field_rows(template):
    namespace, _, element_name = template.tag.rpartition("}")
    if element_name != "template" or not namespace.startswith(
        "{http://www.xfa.org/schema/xfa-template/"
    ):
        raise ValueError("Expected an XFA template XML root.")
    prefix = namespace + "}"
    tags = {"t": namespace[1:]}
    controls = {prefix + kind for kind in CONTROLS}

    rows = []
    pending = [(child, "") for child in reversed(template)]
    while pending:
        child, path = pending.pop()
        if not child.tag.startswith(prefix):
            continue
        kind = child.tag[len(prefix):]
        name = child.get("name")
        if kind in CONTAINERS:
            if name:
                path += "/" + name
            pending.extend((item, path) for item in reversed(child))
        elif kind == "field":
            label = child.findtext("t:caption/t:value/t:text", default="", namespaces=tags)
            binding = child.find("t:bind", tags)
            ui = child.find("t:ui", tags)
            control = None
            if ui is not None:
                for item in ui:
                    if item.tag in controls:
                        control = item.tag[len(prefix):]
                        break
            rows.append({
                "path": path + "/" + (name or "[field]"),
                "label": label.strip() or None,
                "control": control,
                "binding": binding.get("ref") if binding is not None else None,
            })
    return rows


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("pdf", type=Path, help="local PDF with a packetized XFA form")
    args = parser.parse_args()
    try:
        with args.pdf.open("rb") as source:
            reader = PdfReader(source)
            if reader.is_encrypted:
                raise ValueError("Encrypted PDFs are unsupported.")
            rows = field_rows(read_template(reader))
        # Wrap standard output (fd 1) so encoding and flush errors are handled here.
        with open(1, "w", encoding="utf-8", closefd=False) as output:
            print(json.dumps(rows, indent=2, ensure_ascii=False), file=output)
    except (
        OSError, PyPdfError, DependencyError, ElementTree.ParseError,
        ValueError, LookupError, NotImplementedError, RecursionError,
    ) as error:
        print(f"list_fields: {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
