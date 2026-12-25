"""Windows Credential Manager, scoped to this user and this workstation."""

import ctypes as ct
import os
from ctypes import wintypes as wt

TARGET = "ForgeHacks2026/OpenAI/Monitoring"
GENERIC = 1
LOCAL_MACHINE = 2


class Credential(ct.Structure):
    _fields_ = [
        ("Flags", wt.DWORD),
        ("Type", wt.DWORD),
        ("TargetName", wt.LPWSTR),
        ("Comment", wt.LPWSTR),
        ("LastWritten", wt.FILETIME),
        ("CredentialBlobSize", wt.DWORD),
        ("CredentialBlob", ct.c_void_p),
        ("Persist", wt.DWORD),
        ("AttributeCount", wt.DWORD),
        ("Attributes", ct.c_void_p),
        ("TargetAlias", wt.LPWSTR),
        ("UserName", wt.LPWSTR),
    ]


def vault():
    api = ct.WinDLL("advapi32", use_last_error=True)
    api.CredReadW.argtypes = [
        wt.LPCWSTR,
        wt.DWORD,
        wt.DWORD,
        ct.POINTER(ct.POINTER(Credential)),
    ]
    api.CredWriteW.argtypes = [ct.POINTER(Credential), wt.DWORD]
    api.CredFree.argtypes = [ct.c_void_p]
    api.CredFree.restype = None
    return api


def read_key(target=TARGET):
    if os.name != "nt":
        return None
    api = vault()
    ptr = ct.POINTER(Credential)()
    if not api.CredReadW(target, GENERIC, 0, ct.byref(ptr)):
        if ct.get_last_error() == 1168:
            return None
        raise ct.WinError(ct.get_last_error())
    try:
        row = ptr.contents
        return ct.string_at(row.CredentialBlob, row.CredentialBlobSize).decode(
            "utf-16-le"
        )
    finally:
        api.CredFree(ptr)


def save_key(key, target=TARGET):
    if (
        not key.startswith("sk-")
        or not 30 <= len(key) <= 1000
        or not key.isascii()
        or not key.isprintable()
        or " " in key
    ):
        raise ValueError("Invalid API key format")
    data = ct.create_string_buffer(key.encode("utf-16-le"))
    cred = Credential(
        Type=GENERIC,
        TargetName=target,
        UserName=target,
        CredentialBlob=ct.addressof(data),
        CredentialBlobSize=ct.sizeof(data) - 1,
        Persist=LOCAL_MACHINE,
    )
    try:
        if not vault().CredWriteW(ct.byref(cred), 0):
            raise ct.WinError(ct.get_last_error())
    finally:
        ct.memset(data, 0, ct.sizeof(data))
