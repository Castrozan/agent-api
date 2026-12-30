import ctypes
import os
import socket


def launchd_socket(name: str) -> socket.socket:
    system = ctypes.CDLL(None, use_errno=True)
    descriptors = ctypes.POINTER(ctypes.c_int)()
    count = ctypes.c_size_t()
    error = system.launch_activate_socket(
        name.encode(), ctypes.byref(descriptors), ctypes.byref(count)
    )
    if error:
        raise OSError(error, f"launchd gave no socket named {name}: {os.strerror(error)}")
    opened = [descriptors[index] for index in range(count.value)]
    system.free(descriptors)
    if len(opened) != 1:
        raise RuntimeError(f"launchd gave {len(opened)} sockets named {name}, not one")
    return socket.socket(fileno=opened[0])


def listening_socket(port: int) -> socket.socket:
    return socket.create_server(("127.0.0.1", port))
