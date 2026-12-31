#!/usr/bin/env python3
"""Patch a Yandex Maps 31.1.5 APKM/APK with the ReVanced patch bundle.

The script extracts base.apk + split configs, runs ReVanced CLI with yandex-maps-m3e.rvp,
then signs the patched base and all original split configs with the same debug key using
uber-apk-signer and produces an installable .apks archive.

Why the script signs manually: ReVanced CLI 6.0.0-all.jar currently throws
"JCE cannot authenticate the provider BC" while signing on some desktop JVMs after the
patch has already been applied successfully (the aligned patched APK is left at
<temporary-files>/<input-name>). The script detects that and signs the intermediate APK.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import urllib.request
import zipfile
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
CLI_VERSION = "6.0.0"
CLI_URL = f"https://github.com/ReVanced/revanced-cli/releases/download/v{CLI_VERSION}/revanced-cli-{CLI_VERSION}-all.jar"
RVP_NAME = "yandex-maps-m3e.rvp"
RVP_RELEASE_URL = f"https://github.com/Exeshn1k/revanced-yandex-maps-m3e/releases/latest/download/{RVP_NAME}"
UBER_RELEASES_API = "https://api.github.com/repos/patrickfav/uber-apk-signer/releases/latest"


def cache_dir() -> Path:
    # Use the real user home instead of %LOCALAPPDATA%: Store-packaged Python may redirect
    # LOCALAPPDATA to an MSIX LocalCache path that child processes such as java.exe cannot see.
    base = Path(os.environ.get("XDG_CACHE_HOME") or (Path.home() / ".cache"))
    path = base / "revanced-yandex-maps-m3e"
    path.mkdir(parents=True, exist_ok=True)
    return path


def download(url: str, dest: Path, *, api: bool = False) -> Path:
    if dest.exists() and dest.stat().st_size > 0:
        return dest
    print(f"Downloading {url}")
    req = urllib.request.Request(url, headers={"User-Agent": "revanced-yandex-maps-m3e/1.0"})
    dest.parent.mkdir(parents=True, exist_ok=True)
    tmp = dest.with_suffix(dest.suffix + ".part")
    with urllib.request.urlopen(req, timeout=120) as response, tmp.open("wb") as out:
        shutil.copyfileobj(response, out)
    tmp.replace(dest)
    return dest


def java_bin() -> str:
    java_home = os.environ.get("JAVA_HOME")
    if java_home:
        candidate = Path(java_home) / "bin" / ("java.exe" if os.name == "nt" else "java")
        if candidate.exists():
            return str(candidate)
    found = shutil.which("java")
    if not found:
        raise SystemExit("Java not found. Install JDK 17+ and add java to PATH.")
    return found


def get_uber_signer(cache: Path) -> Path:
    target = cache / "uber-apk-signer.jar"
    if target.exists() and target.stat().st_size > 0:
        return target
    req = urllib.request.Request(UBER_RELEASES_API, headers={"User-Agent": "revanced-yandex-maps-m3e/1.0"})
    with urllib.request.urlopen(req, timeout=60) as response:
        release = json.load(response)
    jars = [a for a in release.get("assets", []) if a.get("name", "").endswith(".jar")]
    if not jars:
        raise SystemExit("Could not find uber-apk-signer jar in latest GitHub release.")
    return download(jars[0]["browser_download_url"], target)


def resolve_rvp(arg: str | None, cache: Path) -> Path:
    if arg:
        path = Path(arg).expanduser().resolve()
        if not path.exists():
            raise SystemExit(f"RVP not found: {path}")
        return path
    local = REPO / "patches" / "build" / "libs" / RVP_NAME
    if local.exists():
        return local
    return download(RVP_RELEASE_URL, cache / RVP_NAME)


def resolve_cli(cache: Path) -> Path:
    return download(CLI_URL, cache / f"revanced-cli-{CLI_VERSION}-all.jar")


def extract_input(input_path: Path, work: Path) -> tuple[Path, list[Path], bytes | None]:
    work.mkdir(parents=True, exist_ok=True)
    base = work / "base.apk"
    splits: list[Path] = []
    info: bytes | None = None
    if input_path.suffix.lower() == ".apk":
        shutil.copy2(input_path, base)
        return base, splits, info
    with zipfile.ZipFile(input_path) as z:
        names = z.namelist()
        if "base.apk" not in names:
            raise SystemExit(f"base.apk not found inside {input_path}")
        with z.open("base.apk") as src, base.open("wb") as dst:
            shutil.copyfileobj(src, dst)
        for name in names:
            if re.match(r"^split_config\..*\.apk$", name):
                target = work / Path(name).name
                with z.open(name) as src, target.open("wb") as dst:
                    shutil.copyfileobj(src, dst)
                splits.append(target)
        if "info.json" in names:
            info = z.read("info.json")
    return base, splits, info


def run_cli_patch(java: str, cli: Path, rvp: Path, base: Path, work: Path) -> Path:
    cli_out = work / "cli-output.apk"
    cli_tmp = work / "cli-temp"
    if cli_out.exists():
        cli_out.unlink()
    # Do not select patches by name on the command line: Java on Windows may receive Cyrillic
    # arguments through the ANSI code page and then matches no patch. The main patch is enabled
    # by default and its resource patch is an automatic dependency.
    cmd = [
        java, "-Xmx6g", "-jar", str(cli),
        "patch", "-bp", str(rvp),
        "-o", str(cli_out), "-t", str(cli_tmp),
        str(base),
    ]
    print("Running ReVanced CLI...")
    result = subprocess.run(cmd)
    candidates = [p for p in (cli_out, cli_tmp / base.name) if p.exists() and p.stat().st_size > 100_000]
    if not candidates:
        raise SystemExit(
            f"ReVanced CLI failed (exit {result.returncode}) and no patched APK was found. "
            "Check that the input is Yandex Maps 31.1.5 and the RVP matches this version.",
        )
    # Prefer the CLI output if it was signed, otherwise use the aligned patched temp APK.
    patched = candidates[0]
    with zipfile.ZipFile(patched) as z:
        dex_names = [n for n in z.namelist() if n.endswith(".dex")]
        has_classes = any(b"M3SettingsActivity" in z.read(n) for n in dex_names)
        has_resources = "res/drawable/m3e_splash_logo.xml" in z.namelist()
    if not (has_classes and has_resources):
        raise SystemExit(
            "ReVanced CLI did not apply the M3 patch (patched APK contains neither the M3 classes "
            "nor the resource overlay). Make sure you are using yandex-maps-m3e.rvp and Yandex Maps 31.1.5.",
        )
    if patched == cli_tmp / base.name:
        print(
            "ReVanced CLI applied the patch but failed at its built-in JCE signer "
            f"(exit {result.returncode}); using the aligned patched APK and uber-apk-signer.",
        )
    return patched


def sign_apks(java: str, signer: Path, patched_base: Path, splits: list[Path], work: Path) -> list[Path]:
    sign_in = work / "sign-in"
    sign_out = work / "sign-out"
    for directory in (sign_in, sign_out):
        if directory.exists():
            shutil.rmtree(directory)
        directory.mkdir(parents=True)
    shutil.copy2(patched_base, sign_in / "base.apk")
    for split in splits:
        shutil.copy2(split, sign_in / split.name)
    print("Signing patched base + split configs with uber-apk-signer...")
    result = subprocess.run(
        [java, "-jar", str(signer), "--allowResign", "-a", str(sign_in), "-o", str(sign_out)],
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
        encoding="utf-8",
        errors="replace",
    )
    if result.returncode != 0:
        print(result.stdout)
        raise SystemExit(f"uber-apk-signer failed with exit {result.returncode}")
    signed = sorted(sign_out.glob("*-aligned-debugSigned.apk"))
    if not signed:
        raise SystemExit("uber-apk-signer produced no signed APKs.")
    return signed


def main() -> int:
    parser = argparse.ArgumentParser(description="Patch Yandex Maps 31.1.5 with the M3 Expressive ReVanced patch.")
    parser.add_argument("apkm", type=Path, help="Input APKM (preferred) or base APK")
    parser.add_argument("-o", "--out", type=Path, default=Path("dist"), help="Output directory (default: dist)")
    parser.add_argument("--rvp", help="Path to yandex-maps-m3e.rvp (default: local build or latest release)")
    parser.add_argument("--keep-temp", action="store_true", help="Keep temporary files")
    args = parser.parse_args()

    if not args.apkm.exists():
        raise SystemExit(f"Input file not found: {args.apkm}")
    out: Path = args.out.resolve()
    out.mkdir(parents=True, exist_ok=True)

    cache = cache_dir()
    java = java_bin()
    rvp = resolve_rvp(args.rvp, cache)
    cli = resolve_cli(cache)
    signer = get_uber_signer(cache)

    work = Path(tempfile.mkdtemp(prefix=".m3e-patch-", dir=str(out)))
    try:
        base, splits, info = extract_input(args.apkm, work / "input")
        patched_base = run_cli_patch(java, cli, rvp, base, work)
        signed_files = sign_apks(java, signer, patched_base, splits, work)

        apks_dir = out / "apks"
        if apks_dir.exists():
            shutil.rmtree(apks_dir)
        apks_dir.mkdir(parents=True)
        installed: list[Path] = []
        for signed in signed_files:
            clean = signed.name.replace("-aligned-debugSigned.apk", ".apk")
            target = apks_dir / clean
            shutil.copy2(signed, target)
            installed.append(target)

        apks_zip = out / "YandexMaps-31.1.5-m3e-revanced.apks"
        if apks_zip.exists():
            apks_zip.unlink()
        with zipfile.ZipFile(apks_zip, "w", zipfile.ZIP_DEFLATED) as z:
            for apk in sorted(apks_dir.glob("*.apk")):
                z.write(apk, apk.name)
            if info is not None:
                z.writestr("info.json", info)

        print()
        print("Done.")
        print("Signed APKs:", apks_dir)
        print("APKS archive:", apks_zip)
        print("Install (uninstall the official / previously signed Yandex Maps first):")
        print(f'  adb install-multiple -r "{apks_dir / "base.apk"}" ' + " ".join(
            f'"{p}"' for p in sorted(apks_dir.glob("split_config.*.apk"))
        ))
        return 0
    finally:
        if not args.keep_temp and work.exists():
            shutil.rmtree(work, ignore_errors=True)


if __name__ == "__main__":
    sys.exit(main())
