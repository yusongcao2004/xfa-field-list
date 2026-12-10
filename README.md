# xfa-field-list

English · [简体中文](README.zh-CN.md) · [Deutsch](README.de.md)

I use this script to find the field name behind a caption in an XFA form. It opens a local PDF for reading, extracts the XFA packet named `template` and prints a UTF-8 JSON array in template order. Each row contains the field path, plain text caption, control type and explicit binding reference. The script skips the packet that holds filled values.

## Run the example

I tested with Python 3.12.16 and pypdf 6.21.4. The example uses a shell with `diff` and assumes `python3` runs that Python environment. Install pypdf version 6.21.4 with pip in that environment if needed. From the repository root, I generate a synthetic form with one kiln setting, list its fields and compare the output with the expected JSON.

```sh
python3 make_sample.py sample.pdf
python3 list_fields.py sample.pdf > actual.json
diff -u expected.json actual.json
```

The field with caption `Target cone` has the path `/firingPlan/targetCone`. A successful comparison prints nothing. The generator requires a new output filename. To list fields in another PDF, pass its path to `list_fields.py`. Quote paths that contain spaces.

I run the tests from the same directory.

```sh
python3 -m unittest discover -s tests -v
```

## Limits

The path joins the names of enclosing template containers and the field with a slash. It skips unnamed containers and uses `[field]` for an unnamed field. Repeated names can give the same path.

Missing metadata appears as `null`. I read captions from plain text and copy binding references as written. The list describes the stored template. Fields created by scripts while the form is open are outside its scope.

A supported template with no fields produces `[]`. The script reports an error on standard error and exits with status 1 for an ordinary PDF, an encrypted PDF, a single-stream XFA form or a packet array with no template. I tested with synthetic files.
