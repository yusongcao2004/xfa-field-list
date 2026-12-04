import io
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from xml.etree import ElementTree

from pypdf import PdfReader, PdfWriter
from pypdf.errors import DependencyError
from pypdf.generic import DecodedStreamObject, NameObject, TextStringObject

from list_fields import field_rows, main as list_main, read_template
from make_sample import main as sample_main, sample_pdf


ROOT = Path(__file__).resolve().parents[1]


def reader_for(writer):
    buffer = io.BytesIO()
    writer.write(buffer)
    buffer.seek(0)
    return PdfReader(buffer)


class TemplateTests(unittest.TestCase):
    def test_example_and_read_only_input(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "kiln.pdf"
            subprocess.run([sys.executable, ROOT / "make_sample.py", path], check=True)
            before = path.read_bytes()
            result = subprocess.run(
                [sys.executable, ROOT / "list_fields.py", path],
                capture_output=True, encoding="utf-8", check=True,
            )
            self.assertEqual(result.stdout, (ROOT / "expected.json").read_text(encoding="utf-8"))
            self.assertEqual(result.stderr, "")
            self.assertEqual(path.read_bytes(), before)

    def test_plain_pdf(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "blank.pdf"
            writer = PdfWriter()
            writer.add_blank_page(width=200, height=200)
            writer.write(path)
            result = subprocess.run(
                [sys.executable, ROOT / "list_fields.py", path], capture_output=True, text=True
            )
            self.assertEqual(result.returncode, 1)
            self.assertEqual(result.stdout, "")
            self.assertEqual(result.stderr, "list_fields: This PDF has no XFA form.\n")

    def test_non_ascii_field_with_ascii_stdout(self):
        writer = sample_pdf()
        stream = writer.root_object["/AcroForm"]["/XFA"][3].get_object()
        stream.set_data(
            ('<?xml version="1.0" encoding="iso-8859-1"?>'
             '<template xmlns="http://www.xfa.org/schema/xfa-template/3.3/">'
             '<field name="cône"/></template>').encode("latin-1")
        )
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "four & cône.pdf"
            writer.write(path)
            result = subprocess.run(
                [sys.executable, ROOT / "list_fields.py", path], capture_output=True,
                env={**os.environ, "PYTHONIOENCODING": "ascii"},
            )
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(json.loads(result.stdout.decode("utf-8"))[0]["path"], "/cône")

    def test_unknown_xml_encoding_and_unsupported_pdf_filter(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "template.pdf"
            for case in ("encoding", "filter"):
                with self.subTest(case=case):
                    writer = sample_pdf()
                    stream = writer.root_object["/AcroForm"]["/XFA"][3].get_object()
                    if case == "encoding":
                        stream.set_data(b'<?xml version="1.0" encoding="unknown-charset"?><template/>')
                    else:
                        stream[NameObject("/Filter")] = NameObject("/UnknownFilter")
                    writer.write(path)
                    result = subprocess.run(
                        [sys.executable, ROOT / "list_fields.py", path], capture_output=True,
                    )
                    self.assertEqual(result.returncode, 1)
                    self.assertEqual(result.stdout, b"")
                    self.assertTrue(result.stderr.startswith(b"list_fields: "), result.stderr)
                    self.assertIn(case.encode(), result.stderr.lower())

    def test_closed_output_pipe(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "kiln.pdf"
            sample_pdf().write(path)
            read_fd, write_fd = os.pipe()
            os.close(read_fd)
            with os.fdopen(write_fd, "wb") as output:
                result = subprocess.run(
                    [sys.executable, ROOT / "list_fields.py", path],
                    stdout=output, stderr=subprocess.PIPE,
                )
        self.assertEqual(result.returncode, 1, result.stderr)
        self.assertTrue(result.stderr.startswith(b"list_fields: "), result.stderr)
        self.assertNotIn(b"Exception ignored", result.stderr)

    def test_missing_optional_pdf_decoder(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "kiln.pdf"
            sample_pdf().write(path)
            with (
                patch.object(sys, "argv", ["list_fields.py", str(path)]),
                patch("list_fields.read_template", side_effect=DependencyError("decoder unavailable")),
                patch.object(sys, "stderr", new_callable=io.StringIO) as errors,
            ):
                self.assertEqual(list_main(), 1)
            self.assertEqual(errors.getvalue(), "list_fields: decoder unavailable\n")

    @unittest.skipUnless(os.name == "posix", "uses shell file descriptor redirection")
    def test_closed_stdout_descriptor(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "kiln.pdf"
            sample_pdf().write(path)
            result = subprocess.run(
                ["sh", "-c", 'exec "$@" >&-', "sh", sys.executable, ROOT / "list_fields.py", path],
                capture_output=True,
            )
        self.assertEqual(result.returncode, 1)
        self.assertTrue(result.stderr.startswith(b"list_fields: "), result.stderr)

    def test_only_template_packet_is_resolved(self):
        writer = sample_pdf()
        packets = writer.root_object["/AcroForm"]["/XFA"]
        datasets = DecodedStreamObject()
        datasets.set_data(b'<datasets><firing><targetCone>6</targetCone></firing></datasets>')
        packets[2:2] = [TextStringObject("datasets"), writer._add_object(datasets)]
        reader = reader_for(writer)
        pairs = reader.root_object["/AcroForm"]["/XFA"]
        other_ids = {ref.idnum for name, ref in zip(pairs[::2], pairs[1::2]) if name != "template"}
        with patch.object(reader, "get_object", wraps=reader.get_object) as lookup:
            rows = field_rows(read_template(reader))
        visited_ids = {call.args[0].idnum for call in lookup.call_args_list}
        self.assertFalse(visited_ids & other_ids)
        self.assertEqual(rows, json.loads((ROOT / "expected.json").read_bytes()))

    def test_indirect_template_packet_name(self):
        writer = sample_pdf()
        pairs = writer.root_object["/AcroForm"]["/XFA"]
        pairs[2] = writer._add_object(TextStringObject("template"))
        rows = field_rows(read_template(reader_for(writer)))
        self.assertEqual(rows, json.loads((ROOT / "expected.json").read_bytes()))

    def test_deeply_nested_containers(self):
        tag = "{http://www.xfa.org/schema/xfa-template/3.3/}"
        template = ElementTree.Element(tag + "template")
        parent = ElementTree.SubElement(template, tag + "subform", name="kiln")
        for _ in range(1100):
            parent = ElementTree.SubElement(parent, tag + "subform")
        ElementTree.SubElement(parent, tag + "field", name="cone")
        ElementTree.SubElement(template, tag + "field", name="finish")
        paths = [row["path"] for row in field_rows(template)]
        self.assertEqual(paths, ["/kiln/cone", "/finish"])

    def test_single_stream_and_missing_template(self):
        writer = sample_pdf()
        form = writer.root_object["/AcroForm"]
        pairs = form["/XFA"]
        template_ref = pairs[3]
        del pairs[2:4]
        with self.assertRaisesRegex(ValueError, "no template packet"):
            read_template(reader_for(writer))
        form[NameObject("/XFA")] = template_ref
        with self.assertRaisesRegex(ValueError, "Single-stream"):
            read_template(reader_for(writer))

    def test_failed_sample_write_allows_retry(self):
        def partial_write(stream):
            stream.write(b"%PDF-")
            raise OSError("disk full")

        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "kiln sample.pdf"
            with (
                patch.object(sys, "argv", ["make_sample.py", str(path)]),
                patch.object(sys, "stderr", new_callable=io.StringIO) as errors,
            ):
                with patch.object(PdfWriter, "write", side_effect=partial_write):
                    with self.assertRaises(SystemExit) as failure:
                        sample_main()
                self.assertEqual(failure.exception.code, 1)
                self.assertIn("disk full", errors.getvalue())
                self.assertFalse(path.exists())
                sample_main()
                original = path.read_bytes()
                with self.assertRaises(SystemExit) as exists:
                    sample_main()
                self.assertEqual(exists.exception.code, 1)
                self.assertEqual(path.read_bytes(), original)

    def test_document_order_and_missing_metadata(self):
        template = ElementTree.fromstring("""
            <template xmlns="http://www.xfa.org/schema/xfa-template/3.3/">
              <subform name="shelf"><subform>
                <field name="glaze"><ui><picture/><textEdit/></ui></field>
                <field><value><text>chalk blue</text></value></field>
              </subform></subform>
            </template>""")
        self.assertEqual(field_rows(template), [
            {"path": "/shelf/glaze", "label": None, "control": "textEdit", "binding": None},
            {"path": "/shelf/[field]", "label": None, "control": None, "binding": None},
        ])


if __name__ == "__main__":
    unittest.main()
