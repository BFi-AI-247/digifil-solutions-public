# SFTP-Pakete für Python – Liste

Diese Liste gehört zum Werkzeugblatt local_python_sftp der Bauvorgabe (Regel 1: Pakete liegen im Repo des Werkzeugs und
werden nicht beim Nutzer nachgeladen). Sie nennt die Pakete, mit denen der SFTP-Abruf gebaut und geprüft wurde: paramiko
5.1.0 und seine Abhängigkeiten für CPython 3.14 unter Windows 64 Bit.

Die Dateien selbst liegen hier nicht. Jede Datei gibt es auf der Projektseite bei PyPI (Abschnitt „Download files“).
Nach dem Laden die SHA-256 mit dieser Liste vergleichen; weicht sie ab, die Datei nicht verwenden.

| Paket | Fassung | Lizenz | Datei | Byte | SHA-256 | PyPI |
|---|---|---|---|---:|---|---|
| paramiko | 5.1.0 | LGPL-2.1 | `paramiko-5.1.0-py3-none-any.whl` | 211623 | `d9fe6d67a9d0bbf3eb85b051d26ab850b678c02d060f32915b944e5ca6d0d9e1` | https://pypi.org/project/paramiko/5.1.0/#files |
| cryptography | 50.0.1 | Apache-2.0 OR BSD-3-Clause | `cryptography-50.0.1-cp39-abi3-win_amd64.whl` | 3875429 | `55d16b1ef3ee0958d893a977b19777887e546c9954ea81b200c3301a864013f2` | https://pypi.org/project/cryptography/50.0.1/#files |
| cffi | 2.1.1 | MIT-0 | `cffi-2.1.1-cp314-cp314-win_amd64.whl` | 187949 | `3222ba5d678f80a030e6afbcc33dc1ae5cb45facabb61cee2c7016b8432fde48` | https://pypi.org/project/cffi/2.1.1/#files |
| pycparser | 3.0 | BSD-3-Clause | `pycparser-3.0-py3-none-any.whl` | 48172 | `b727414169a36b7d524c1c3e31839a521725078d7b2ff038656844266160a992` | https://pypi.org/project/pycparser/3.0/#files |
| bcrypt | 5.0.0 | Apache-2.0 | `bcrypt-5.0.0-cp38-abi3-win_amd64.whl` | 150881 | `35a77ec55b541e5e583eb3436ffbbf53b0ffa1fa16ca6782279daf95d146dcd9` | https://pypi.org/project/bcrypt/5.0.0/#files |
| PyNaCl | 1.6.2 | Apache-2.0 | `pynacl-1.6.2-cp38-abi3-win_amd64.whl` | 239754 | `62985f233210dee6548c223301b6c25440852e13d59a8b81490203c3227c5ba0` | https://pypi.org/project/PyNaCl/1.6.2/#files |
| invoke | 2.2.0 | BSD | `invoke-2.2.0-py3-none-any.whl` | 160274 | `6ea924cc53d4f78e3d98bc436b08069a03077e6f85ad1ddaa8a116d7dad15820` | https://pypi.org/project/invoke/2.2.0/#files |

Abhängigkeiten (aus den Paketdaten): paramiko braucht bcrypt, cryptography, invoke und PyNaCl · cryptography braucht cffi ·
cffi braucht pycparser · PyNaCl braucht cffi.

Auswahl der Datei je Paket: zuerst `cp314-cp314-win_amd64`, sonst `cpXY-abi3-win_amd64` mit XY höchstens 14, sonst
`py3-none-any`. Nie `cp314t` (freies Threading) und nie `pp…` (PyPy).

Prüfstand: Die SHA-256 sind an den Dateien gemessen, mit denen gebaut wurde. Gegen die Angaben von PyPI ist bisher nur
paramiko abgeglichen.
