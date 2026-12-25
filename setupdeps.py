import argparse
import os
import platform
import shutil
import subprocess
import sys
from pathlib import Path


def run_cmd(cmd, cwd=None):
    print(f"[RUN] {' '.join(str(c) for c in cmd)}")
    subprocess.run([str(c) for c in cmd], cwd=cwd, check=True)


def check_tool(name):
    found = shutil.which(name)
    if found:
        print(f"[OK] {name} found: {found}")
        return True
    print(f"[MISSING] {name} was not found in PATH.")
    return False


def check_cpp_toolchain():
    system = platform.system()
    if system == "Windows":
        vswhere = Path(os.environ.get("ProgramFiles(x86)", r"C:\Program Files (x86)")) / (
            r"Microsoft Visual Studio\Installer\vswhere.exe"
        )
        if vswhere.exists():
            result = subprocess.run(
                [
                    str(vswhere),
                    "-latest",
                    "-products",
                    "*",
                    "-requires",
                    "Microsoft.VisualStudio.Component.VC.Tools.x86.x64",
                    "-property",
                    "installationPath",
                ],
                capture_output=True,
                text=True,
                check=False,
            )
            vs_path = result.stdout.strip()
            if vs_path:
                print(f"[OK] Visual Studio C++ tools found: {vs_path}")
                return True
        if shutil.which("cl.exe") or shutil.which("g++"):
            print("[OK] C++ compiler found in PATH.")
            return True
        print("[MISSING] Visual Studio C++ tools (MSVC) not detected.")
        return False

    for compiler in ("g++", "clang++"):
        if check_tool(compiler):
            return True
    return False


def clone_or_update(repo_url, dest_dir, label):
    if not (dest_dir / ".git").exists():
        print(f"[CLONE] Cloning {label}...")
        run_cmd(["git", "clone", "--recursive", repo_url, dest_dir])
    else:
        print(f"[UPDATE] Updating {label} submodules...")
        run_cmd(["git", "-C", dest_dir, "submodule", "update", "--init", "--recursive"])


def is_already_built(marker_path, required_dirs=None, force=False):
    if force:
        return False
    if not marker_path.exists():
        return False
    if required_dirs:
        for d in required_dirs:
            if not d.exists():
                return False
    return True


def main():
    parser = argparse.ArgumentParser(description="Clone and build MAVSDK and CHAI3D.")
    parser.add_argument("--config", default="Release", choices=["Debug", "Release"])
    parser.add_argument(
        "--force",
        action="store_true",
        help="Force reconfigure and rebuild even if a dependency is already built.",
    )
    args = parser.parse_args()

    root_dir = Path(__file__).resolve().parent
    deps_dir = root_dir / "external"
    deps_dir.mkdir(parents=True, exist_ok=True)

    git_ok = check_tool("git")
    cmake_ok = check_tool("cmake")
    cpp_ok = check_cpp_toolchain()

    if not (git_ok and cmake_ok and cpp_ok):
        print(
            "\nInstall missing tools first (Git, CMake, and Visual Studio C++ workload on Windows "
            "or g++/clang++ on Linux/macOS), then re-run setup_deps.py.",
            file=sys.stderr,
        )
        sys.exit(1)

    mavsdk_src = deps_dir / "MAVSDK"
    mavsdk_cpp_src = mavsdk_src / "cpp"
    mavsdk_build = deps_dir / "MAVSDK-build"
    mavsdk_install = deps_dir / "MAVSDK-install"
    mavsdk_marker = mavsdk_build / f".built_{args.config}.done"

    chai3d_src = deps_dir / "chai3d"
    chai3d_build = deps_dir / "chai3d-build"
    chai3d_marker = chai3d_build / f".built_{args.config}.done"

    clone_or_update("https://github.com/mavlink/MAVSDK.git", mavsdk_src, "MAVSDK")
    clone_or_update("https://github.com/chai3d/chai3d.git", chai3d_src, "CHAI3D")

    if not (mavsdk_cpp_src / "CMakeLists.txt").exists():
        raise FileNotFoundError(f"Expected MAVSDK CMakeLists.txt at: {mavsdk_cpp_src / 'CMakeLists.txt'}")

    if is_already_built(mavsdk_marker, required_dirs=[mavsdk_install], force=args.force):
        print(f"[SKIP] MAVSDK ({args.config}) already built and installed.")
    else:
        mavsdk_configure = [
            "cmake",
            "-S",
            mavsdk_cpp_src,
            "-B",
            mavsdk_build,
            f"-DCMAKE_INSTALL_PREFIX={mavsdk_install}",
            f"-DCMAKE_BUILD_TYPE={args.config}",
            "-DBUILD_WITHOUT_CURL=ON",
        ]
        if platform.system() == "Windows":
            mavsdk_configure.extend(["-A", "x64"])

        run_cmd(mavsdk_configure)
        run_cmd(["cmake", "--build", mavsdk_build, "--config", args.config, "--target", "install"])
        mavsdk_marker.write_text("ok", encoding="utf-8")

    if is_already_built(chai3d_marker, required_dirs=[chai3d_build], force=args.force):
        print(f"[SKIP] CHAI3D ({args.config}) already built.")
    else:
        chai3d_configure = [
            "cmake",
            "-S",
            chai3d_src,
            "-B",
            chai3d_build,
            "-DCMAKE_POLICY_VERSION_MINIMUM=3.5",
        ]
        if platform.system() == "Windows":
            chai3d_configure.extend(["-A", "x64"])

        run_cmd(chai3d_configure)
        run_cmd(["cmake", "--build", chai3d_build, "--config", args.config])
        chai3d_marker.write_text("ok", encoding="utf-8")

    print(f"\n[DONE] Dependencies ready in: {deps_dir}")


if __name__ == "__main__":
    main()