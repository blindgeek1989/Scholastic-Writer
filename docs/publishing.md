# Publishing to the NVDA Add-on Store

NV Access asks authors to fill in the submission form themselves. It can't be done from the command line.

## Every release

1. Raise `version` in `addon/manifest.ini`.
2. Test with NVDA using `TESTING.md`. Set `lastTestedNVDAVersion` to the NVDA version you tested with. It must be a version in NV Access's list of NVDA API versions.
3. Add a section to `CHANGELOG.md` and a file under `docs/release-notes/`.
4. Run the tests: `python -m unittest discover tests`
5. Build: `python build.py`
6. Create a GitHub release tagged `v<version>`. Attach the `.nvda-addon` file from `dist`, and use the release notes file as the description.
7. Fill in the store form (below) with the new download link.

Never replace the file on a release that has already been submitted. The store checks that the file at a download link never changes. A new file needs a new version number.

## The store form

Open the Add-on registration form: https://github.com/nvaccess/addon-datastore/issues/new?template=registerAddon.yml

| Field | What to enter for 0.2.0 |
| --- | --- |
| Download URL | https://github.com/blindgeek1989/Scholastic-Writer/releases/download/v0.2.0/scholasticWriting-0.2.0.nvda-addon |
| Source URL | https://github.com/blindgeek1989/Scholastic-Writer |
| Publisher | Aaron Linson |
| Channel | stable |
| License Name | GPL v2 |
| License URL | https://github.com/blindgeek1989/Scholastic-Writer/blob/main/COPYING.txt |

For later versions, change the version number in the Download URL, in both the tag and the file name.

## After submitting

- The form creates an issue and a pull request.
- The first time, NV Access approves you as the publisher for this add-on. That can take up to two weeks. Later updates skip this step.
- Automatic checks and a VirusTotal scan run. If something fails, a comment on the issue explains it. Fix it and submit the form again.
- When the checks pass, the pull request merges on its own and the add-on shows up in the store soon after.

## Coming up

NVDA 2027.1 is planned as a compatibility-breaking release. When its beta is out, test the add-on with it, raise both NVDA version fields, and release an update.
