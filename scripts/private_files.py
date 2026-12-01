"""Private local I/O for client bundles. Every path component is opened without following links."""
import contextlib
import ctypes
import errno
import os
from pathlib import Path
import secrets
import stat
import sys


class PrivatePathError(ValueError):
    pass


def require(ok):
    if not ok:
        raise PrivatePathError("private location or file checks failed")


def check_acl(fd):
    if sys.platform.startswith("linux"):
        # A POSIX access ACL's mask is also bounded by group mode bits. Reject
        # ACLs explicitly, including inheritable directory ACLs.
        require(not any("acl" in name.lower() for name in os.listxattr(fd)))
    elif sys.platform == "darwin":
        libc = ctypes.CDLL(None, use_errno=True)
        libc.acl_get_fd.restype = ctypes.c_void_p
        acl = libc.acl_get_fd(fd)
        if not acl:
            require(ctypes.get_errno() == errno.ENOENT)
            return
        try:
            entry = ctypes.c_void_p()
            # Darwin returns zero for an entry, -1/ENOENT for an empty ACL.
            result = libc.acl_get_entry(ctypes.c_void_p(acl), 0, ctypes.byref(entry))
            while result == 0:
                tag = ctypes.c_int()
                require(libc.acl_get_tag_type(entry, ctypes.byref(tag)) == 0)
                require(tag.value == 2)  # ACL_EXTENDED_DENY grants no access.
                result = libc.acl_get_entry(ctypes.c_void_p(acl), -1, ctypes.byref(entry))
            require(result == -1 and ctypes.get_errno() == errno.ENOENT)
        finally:
            libc.acl_free(ctypes.c_void_p(acl))
    else:
        raise PrivatePathError("private filesystem checks unavailable")


def check_private(fd, *, directory):
    info = os.fstat(fd)
    require(info.st_uid == os.geteuid() and (info.st_mode & 0o077) == 0)
    if directory:
        require(stat.S_ISDIR(info.st_mode))
    else:
        require(stat.S_ISREG(info.st_mode) and info.st_nlink == 1)
    check_acl(fd)


DIR_FLAGS = os.O_RDONLY | getattr(os, "O_DIRECTORY", 0) | getattr(os, "O_NOFOLLOW", 0)
PUBLIC_COMPONENTS = {".git", "www", "wwwroot", "htdocs", "public_html", "public", "webroot", "sites"}


def entry_exists(directory, name):
    try:
        os.stat(name, dir_fd=directory, follow_symlinks=False)
        return True
    except FileNotFoundError:
        return False


@contextlib.contextmanager
def private_parent(path):
    path = Path(path)
    require(sys.platform in {"darwin", "linux"} and hasattr(os, "O_NOFOLLOW"))
    require(path.anchor == "/" and path.name and ".." not in path.parts)
    require(not PUBLIC_COMPONENTS.intersection(part.lower() for part in path.parts))
    require(not path.is_relative_to("/srv/http"))
    fd = os.open("/", DIR_FLAGS)
    try:
        for component in path.parent.parts[1:]:
            child = os.open(component, DIR_FLAGS, dir_fd=fd)
            os.close(fd)
            fd = child
            info = os.fstat(fd)
            require(info.st_uid in {0, os.geteuid()})
            require(not info.st_mode & 0o022 or
                    (info.st_uid == 0 and info.st_mode & stat.S_ISVTX))
            check_acl(fd)
            if entry_exists(fd, ".git") or all(entry_exists(fd, item) for item in ("HEAD", "objects", "refs")):
                raise PrivatePathError("repository location")
        check_private(fd, directory=True)
        yield fd, path.name
    finally:
        os.close(fd)


def read_private(path):
    with private_parent(path) as (parent, name):
        flags = os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK
        fd = os.open(name, flags, dir_fd=parent)
        with os.fdopen(fd, "rb") as stream:
            check_private(fd, directory=False)
            data = stream.read(65537)
            require(len(data) <= 65536)
            return data.decode("utf-8")


def publish(parent, staging, name):
    # POSIX rename alone can replace an existing empty directory. Both
    # supported kernels provide an atomic, no-replace directory rename.
    libc = ctypes.CDLL(None, use_errno=True)
    if sys.platform == "darwin":
        rename, exclusive = libc.renameatx_np, 4  # RENAME_EXCL
    else:
        rename, exclusive = libc.renameat2, 1  # RENAME_NOREPLACE
    if rename(parent, os.fsencode(staging), parent, os.fsencode(name), exclusive) != 0:
        raise OSError(ctypes.get_errno(), "private publication failed")


def write_bundle(path, artifacts):
    with private_parent(path) as (parent, name):
        if entry_exists(parent, name):
            raise PrivatePathError("destination already exists")
        if not artifacts:
            return
        staging = ".client-" + secrets.token_hex(16)
        os.mkdir(staging, 0o700, dir_fd=parent)
        try:
            directory = os.open(staging, DIR_FLAGS, dir_fd=parent)
            try:
                check_private(directory, directory=True)
                for filename, content in artifacts.items():
                    flags = os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW
                    fd = os.open(filename, flags, 0o600, dir_fd=directory)
                    with os.fdopen(fd, "w", encoding="utf-8") as stream:
                        check_private(fd, directory=False)
                        stream.write(content)
                        stream.flush()
                        os.fsync(fd)
                publish(parent, staging, name)
            finally:
                # After successful rename the fd identifies the published
                # directory. Never remove its contents.
                os.close(directory)
        except BaseException:
            directory = os.open(staging, DIR_FLAGS, dir_fd=parent)
            try:
                for filename in os.listdir(directory):
                    os.unlink(filename, dir_fd=directory)
            finally:
                os.close(directory)
                os.rmdir(staging, dir_fd=parent)
            raise
