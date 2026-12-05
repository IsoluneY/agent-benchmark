"""Load DeepSeek credentials without storing them in a checkout."""

import os
import stat
import sys
import tempfile
import warnings
from getpass import GetPassWarning, getpass
from pathlib import Path


def credential_path():
    directory = Path.home() / ".agent-benchmark"
    checkout = Path(__file__).resolve().parents[1]
    if directory.is_symlink() or directory.is_junction() or directory.resolve().is_relative_to(checkout):
        raise ValueError("凭据目录须位于工作仓库之外，并且是普通目录。")
    return directory / "deepseek.key"


def validate_key(key):
    if not key or not key.isascii() or not key.isprintable() or any(char.isspace() for char in key):
        raise ValueError("DeepSeek API Key 为空或包含无效字符。")
    return key


def environment_key():
    key = os.getenv("DEEPSEEK_API_KEY", "").strip()
    return validate_key(key) if key else None


def prompt_key():
    if not (sys.stdin.isatty() and sys.stderr.isatty()):
        raise ValueError("请在本机交互式终端运行 auth set，或设置 DEEPSEEK_API_KEY。")
    with warnings.catch_warnings():
        warnings.simplefilter("error", GetPassWarning)
        try:
            key = getpass("DeepSeek API Key（隐藏输入）: ").strip()
        except (GetPassWarning, EOFError) as error:
            raise ValueError("当前终端无法安全地隐藏输入。请换用本机终端。") from error
    return validate_key(key)


def require_private(path, *, directory):
    details = path.lstat()
    expected_type = stat.S_ISDIR if directory else stat.S_ISREG
    if path.is_junction() or not expected_type(details.st_mode):
        raise ValueError("凭据路径包含链接或非常规文件。")
    if os.name != "nt" and (details.st_uid != os.getuid() or details.st_mode & 0o077):
        raise ValueError("凭据文件及其目录须由当前用户持有，且仅允许当前用户访问。")


def windows_dpapi(data, *, encrypt):
    # User-scoped DPAPI keeps the encrypted file tied to the current Windows login.
    import ctypes
    from ctypes import wintypes

    class DataBlob(ctypes.Structure):
        _fields_ = [("size", wintypes.DWORD), ("data", ctypes.c_void_p)]

    crypt32 = ctypes.WinDLL("crypt32", use_last_error=True)
    operation = crypt32.CryptProtectData if encrypt else crypt32.CryptUnprotectData
    operation.argtypes = [ctypes.POINTER(DataBlob), ctypes.c_void_p, ctypes.c_void_p,
                          ctypes.c_void_p, ctypes.c_void_p, wintypes.DWORD, ctypes.POINTER(DataBlob)]
    operation.restype = wintypes.BOOL
    free = ctypes.WinDLL("kernel32").LocalFree
    free.argtypes = [ctypes.c_void_p]
    free.restype = ctypes.c_void_p

    buffer = ctypes.create_string_buffer(data)
    source = DataBlob(len(data), ctypes.addressof(buffer))
    destination = DataBlob()
    ui_forbidden = 0x1  # CRYPTPROTECT_UI_FORBIDDEN
    try:
        if not operation(ctypes.byref(source), None, None, None, None, ui_forbidden, ctypes.byref(destination)):
            raise ValueError("Windows 无法处理本机凭据。请使用当前账号重新运行 auth set。")
        return ctypes.string_at(destination.data, destination.size)
    finally:
        ctypes.memset(source.data, 0, source.size)
        if destination.data:
            ctypes.memset(destination.data, 0, destination.size)
            free(destination.data)


def save_key(key):
    data = validate_key(key).encode("ascii")
    if os.name == "nt":
        data = windows_dpapi(data, encrypt=True)
    path = credential_path()
    path.parent.mkdir(mode=0o700, exist_ok=True)
    require_private(path.parent, directory=True)
    try:
        require_private(path, directory=False)
    except FileNotFoundError:
        pass

    temporary = None
    try:
        with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as handle:
            temporary = Path(handle.name)
            handle.write(data)
        temporary.replace(path)
    finally:
        if temporary is not None:
            temporary.unlink(missing_ok=True)


def saved_key():
    path = credential_path()
    try:
        require_private(path.parent, directory=True)
        require_private(path, directory=False)
        data = path.read_bytes()
    except FileNotFoundError:
        return None
    if os.name == "nt":
        data = windows_dpapi(data, encrypt=False)
    try:
        return validate_key(data.decode("ascii"))
    except ValueError as error:
        raise ValueError("本机凭据无效，请重新运行 auth set。") from error


def clear_key():
    path = credential_path()
    try:
        require_private(path.parent, directory=True)
        require_private(path, directory=False)
        path.unlink()
    except FileNotFoundError:
        pass


def read_api_key():
    return environment_key() or saved_key() or prompt_key()


def manage_credentials(action):
    if action == "set":
        save_key(prompt_key())
        print("DeepSeek API Key 已保存在本机，新终端可直接运行 baseline。")
    elif action == "clear":
        clear_key()
        print("本机保存的 DeepSeek API Key 已清除。")
    elif environment_key():
        print("当前使用环境变量 DEEPSEEK_API_KEY。")
    elif saved_key():
        print("当前使用已保存的本机 DeepSeek 凭据。")
    else:
        print("尚未配置 DeepSeek API Key。运行 auth set 保存凭据。")
    return 0
