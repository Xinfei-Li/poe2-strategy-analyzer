# Third-party notices

The project code, templates, synthetic registry and examples are original project materials under [MIT](LICENSE), copyright 墨客 Mok3. No game artwork, screenshots, real guides or brand icons are included.

The 1.0 registry uses game identifiers, adjacency, and localized names from the [PoE2DB Atlas viewer](https://poe2db.tw/tw/atlas-skill-tree/) and [Atlas Masters](https://poe2db.tw/tw/Atlas_Masters). Source URLs are listed in the data pack. Game names and third-party material remain the property of their respective owners and are outside the project's MIT grant.

The footer is plain text: `Made with GitHub · PoE2 Strategy Analyzer` on the left and `by 墨客 Mok3` on the right. GitHub is a trademark of GitHub, Inc.; the text identifies the development hosting service and does not imply sponsorship or endorsement. There is no GitHub logo or Octicons artwork in this distribution. The former icon distribution / standalone-image logo permission gate does not apply to this text-only package. This does not grant rights to third-party trademarks. See [GitHub trademark policy](https://docs.github.com/en/site-policy/content-removal-policies/github-trademark-policy); no endorsement or trademark license is asserted.

Path of Exile is a trademark of Grinding Gear Games. This is an independent community tool, not an official product. The bundled data is synthetic and is not a current game database.

## Bundled fonts

The two unmodified [Noto Sans regional Regular fonts](https://github.com/notofonts/noto-cjk/tree/f8d157532fbfaeda587e826d4cd5b21a49186f7c/Sans/SubsetOTF) in `templates/fonts/` come from `SC/NotoSansSC-Regular.otf` and `TC/NotoSansTC-Regular.otf`. Copyright 2014-2021 Adobe (http://www.adobe.com/). Noto is a trademark of Google Inc.

The fonts are distributed under the [SIL Open Font License 1.1](templates/fonts/OFL.txt), outside the MIT grant. The license permits embedding and redistribution with software provided the copyright and license accompany the fonts. The fonts may not be sold by themselves.

## Python packages

Python dependencies are installed separately by pip, with their upstream license files and notices. The pinned runtime versions are in [requirements.txt](requirements.txt):

| Dependency | License | Upstream |
|---|---|---|
| attrs | MIT | https://github.com/python-attrs/attrs |
| greenlet | MIT AND PSF-2.0 | https://github.com/python-greenlet/greenlet |
| Jinja2 | BSD-3-Clause | https://github.com/pallets/jinja |
| jsonschema | MIT | https://github.com/python-jsonschema/jsonschema |
| jsonschema-specifications | MIT | https://github.com/python-jsonschema/jsonschema-specifications |
| MarkupSafe | BSD-3-Clause | https://github.com/pallets/markupsafe |
| Playwright | Apache-2.0 | https://github.com/microsoft/playwright-python |
| pyee | MIT | https://github.com/jfhbrook/pyee |
| referencing | MIT | https://github.com/python-jsonschema/referencing |
| rfc3339-validator | MIT | https://github.com/naimetti/rfc3339-validator |
| rpds-py | MIT | https://github.com/crate-py/rpds |
| six | MIT | https://github.com/benjaminp/six |
| typing_extensions | PSF-2.0 | https://github.com/python/typing_extensions |

Chromium is downloaded separately by Playwright and retains the Chromium project's BSD-style license and third-party notices in that installation. It is not bundled in the source ZIP or project wheel. System fonts are used from the user's operating system and are not redistributed. The build uses setuptools (MIT) and wheel (MIT), separately installed build tools.
