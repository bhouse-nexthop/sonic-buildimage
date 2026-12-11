#!/usr/bin/env python3
"""Fail when the Bazel and Make builds name different FIPS packages.

Make installs the prebuilt bundle rules/sonic-fips.mk names (trixie block).
Bazel builds the sonic-fips module MODULE.bazel names, and the VS image test
asserts that the image installs exactly the versions in
src/sonic-fips/host-packages.json. This check compares those with Make's:

- the sonic-fips module version must be "<FIPS_VERSION>-<sonic-fips commit>".
  FIPS_VERSION is the symcrypt-openssl package version and names the bundle;
- every package in host-packages.json must have the version of the matching
  FIPS_*_VERSION (Make's file names drop the Debian epoch, so it is ignored).
"""

import argparse
import json
import re
import sys
from pathlib import Path

# host-packages.json package name -> rules/sonic-fips.mk variable.
FAMILIES = (
    (re.compile(r"symcrypt-openssl"), "FIPS_VERSION"),
    (re.compile(r"openssl|libssl.*"), "FIPS_OPENSSL_VERSION"),
    (re.compile(r"ssh|openssh-.*"), "FIPS_OPENSSH_VERSION"),
    (re.compile(r"(lib)?python3\.\d+(-.*)?"), "FIPS_PYTHON_VERSION"),
    (re.compile(r"libk5crypto3|libkrb5.*|libgssapi-krb5-2|libgssrpc4t64|libkadm5.*|krb5-multidev"),
     "FIPS_KRB5_VERSION"),
    (re.compile(r"golang-.*"), "FIPS_GOLANG_VERSION"),
)


def make_versions(text, env="trixie"):
    """Return the FIPS_* assignments of one BLDENV block of rules/sonic-fips.mk."""
    block = re.search(rf"^ifeq \(\$\(BLDENV\), {env}\)\n(.*?)^endif", text, re.M | re.S)
    if not block:
        raise SystemExit(f"rules/sonic-fips.mk has no {env} block")
    return dict(re.findall(r"^(FIPS_\w+) *= *(\S+)", block.group(1), re.M))


def module_version(text):
    found = re.findall(r'bazel_dep\(\s*name = "sonic-fips",\s*version = "([^"]+)"', text)
    if len(found) != 1:
        raise SystemExit(f"MODULE.bazel: expected one sonic-fips bazel_dep, found {len(found)}")
    return found[0]


def check(make, module, packages):
    errors = []
    prefix, _, commit = module.rpartition("-")
    if prefix != make["FIPS_VERSION"] or not re.fullmatch(r"[0-9a-f]{40}", commit):
        errors.append(f"sonic-fips module {module} is not {make['FIPS_VERSION']}-<sonic-fips commit>")
    for package in packages:
        name, version = package["package"], package["version"].split(":", 1)[-1]
        variable = next((v for pattern, v in FAMILIES if pattern.fullmatch(name)), None)
        if variable is None:
            errors.append(f"{name}: no FIPS_*_VERSION in rules/sonic-fips.mk for this package")
        elif version != make.get(variable):
            errors.append(f"{name}: Bazel {package['version']}, Make {variable} = {make.get(variable)}")
    return errors


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--root", type=Path, default=Path(__file__).resolve().parents[3])
    args = parser.parse_args()
    root = args.root
    errors = check(make_versions((root / "rules/sonic-fips.mk").read_text()),
                   module_version((root / "MODULE.bazel").read_text()),
                   json.loads((root / "src/sonic-fips/host-packages.json").read_text()))
    for error in errors:
        print(error, file=sys.stderr)
    if errors:
        return 1
    print("FIPS versions match")
    return 0


if __name__ == "__main__":
    sys.exit(main())
