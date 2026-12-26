# Step 52 — Optional local menu-image text recognition

The signed-in account page supports an opt-in English PNG menu reader alongside
existing text and voice input. It is OCR, **not** a food-photo classifier or a
vision LLM. Menu text is untrusted, may contain errors, and never enters chat,
the model, prices, profile, or cart automatically. The reader displays a
read-only textarea; a person types the intended dish into chat independently.
Never infer ingredients or allergy safety from OCR.

## Windows (optional)
Install Tesseract 5 with English language data using the installation guide:
https://tesseract-ocr.github.io/tessdoc/Installation.html
Make its executable available on PATH, reopen PowerShell and verify
`tesseract --version` and `tesseract --list-langs` (eng is required).
The ordinary app and regressions remain usable without the optional engine;
the real OCR test will report a skip if the executable is absent.

For a local, non-container deployment in PowerShell:
```powershell
$env:GENIE_USE_LLM = "0"
$env:TWIGGY_ENABLE_LOCAL_OCR = "1"
.\.venv\Scripts\python.exe -m twiggy_deploy.launch
```
Open the local account page printed by Uvicorn (default port 8010).
Sign in with a demo account, expand Read a menu image, choose
`twiggy_ocr/demo_menu.png`, then click Read menu. Check the recognized
text and type a dish query manually. The demo fixture is synthetic,
and its printed prices are not authoritative catalogue prices.
Click Clear image / text to remove the displayed input/output.
Never upload personal photos, documents or sensitive information.

## Security and limits
- Disabled by default; public-origin and container deployments cannot enable it.
- Same-origin guarded POST and valid account session, revalidated commerce token,
  single session lock and global one-scan admission.
- PNG <= 64 KiB (same as existing unified HTTP cap), <= 2,000 px per side,
  <= 1.5 megapixels, non-interlaced 8-bit, CRC and bounded scanline inflation checks.
  Ancillary chunks stripped; animated PNG rejected. Some valid PNGs are unsupported.
- Native Tesseract subprocess with explicit argument vector (no shell),
  filtered environment, 12-second timeout, one OpenMP thread, bounded returned text.
  Image sent only to local server, piped to process; no app-managed image files,
  no external vision API or storage/history. It is not a native-code sandbox.
- Browser uses text values, not HTML, and ignores stale responses after Clear.
  No programmatic chat submit, no payment or cart mutation. Existing profile,
  search and checkout checks remain unchanged.
- Keep the engine patched; this feature is intended for local testing, not public deployment.

## Checks
```powershell
.\.venv\Scripts\python.exe -m unittest twiggy_ocr.test_ocr twiggy_ocr.test_routes -v
```
Native recognition tested on one synthetic English menu with Tesseract 5.5.0
in the development environment, not general image accuracy. Also covers
invalid files, dimensions, CRC, compressed scanline size, metadata, disabled
modes, timeout, no secret inheritance, admission, media types and output bounds.
Account integration test is included in step11.check (real backend execution
pending). UI is tested in a mock DOM, not a physical browser.
