"""Create a one-field kiln schedule as a packetized XFA PDF."""

import argparse
from pathlib import Path

from pypdf import PdfWriter
from pypdf.generic import (
    ArrayObject,
    DecodedStreamObject,
    DictionaryObject,
    NameObject,
    TextStringObject,
)


TEMPLATE = b"""<template xmlns="http://www.xfa.org/schema/xfa-template/3.3/">
  <subform name="firingPlan">
    <field name="targetCone">
      <caption><value><text>Target cone</text></value></caption>
      <ui><numericEdit/></ui>
      <bind match="dataRef" ref="$record.firing.targetCone"/>
    </field>
  </subform>
</template>"""


def sample_pdf():
    writer = PdfWriter()
    writer.pdf_header = "%PDF-1.7"
    writer.add_blank_page(width=400, height=300)
    packets = ArrayObject()
    for name, xml in (
        ("preamble", b'<xdp:xdp xmlns:xdp="http://ns.adobe.com/xdp/">'),
        ("template", TEMPLATE),
        ("postamble", b"</xdp:xdp>"),
    ):
        stream = DecodedStreamObject()
        stream.set_data(xml)
        packets.extend([TextStringObject(name), writer._add_object(stream)])
    form = DictionaryObject({NameObject("/Fields"): ArrayObject(), NameObject("/XFA"): packets})
    writer.root_object[NameObject("/AcroForm")] = writer._add_object(form)
    return writer


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path, help="new PDF to create")
    args = parser.parse_args()
    try:
        writer = sample_pdf()
        target = args.output.open("xb")
        try:
            with target:
                writer.write(target)
        except BaseException:
            args.output.unlink(missing_ok=True)
            raise
    except OSError as error:
        parser.exit(1, f"make_sample: {error}\n")


if __name__ == "__main__":
    main()
