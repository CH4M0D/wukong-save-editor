# Contributing to Wukong Save Editor

Thanks for wanting to help. A change here edits saves people care about, on a console they can't easily repair, so
please keep pull requests small and tested.

## Nobody here will ask you to run a command

Nobody working on this project will ever ask you to paste a command into PowerShell, Terminal or the Run box, or to
download a "fix" from a link in a comment. Comments like that are malware: don't run them, and report the comment.
Download the app only from this repository's [releases](https://github.com/CH4M0D/wukong-save-editor/releases).

## Reporting a problem or asking for a feature

- Use the [issue forms](https://github.com/CH4M0D/wukong-save-editor/issues/new/choose). Say which version (it's at
  the top of the page) and what you did.
- Never attach your save, and remove your PSN name, account ID and IP addresses from logs.
- This is a modified, unofficial version of Save Garage: please don't take problems with it to the Save Garage team.

## Pull requests

- One topic per pull request. Open an issue first for anything large.
- Run the tests before you send it:
  `.venv\Scripts\python -m pytest -q tests/test_wse_brand.py tests/test_wse_phase2.py tests/test_wse_phase3.py tests/test_wse_phase4.py tests/test_wse_phase5.py`
  and add tests for new code. Test with made-up saves (see `tests/test_wse_phase3.py`), never commit a real one.
- Say what you tested on a real PS5, if anything, and on which system software.
- Don't change the PS5 transfer code (`vendor/poc`) or how the data is framed on the wire: a send-back that fails
  part way may not be harmless.
- Keep the attribution line, `NOTICE` and the credits as they are (see [NOTICE](NOTICE), section 7).
- No donation or payment links.

By sending a pull request you agree to license your work under the GNU GPL v3 with the additional terms in `NOTICE`.
