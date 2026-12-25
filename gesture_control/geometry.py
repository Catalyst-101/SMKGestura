import numpy as np


def rotation(x, y, z):
    x, y, z = np.radians([x, y, z])
    c, s = np.cos, np.sin
    return (
        np.array([[c(z), -s(z), 0], [s(z), c(z), 0], [0, 0, 1]])
        @ np.array([[c(y), 0, s(y)], [0, 1, 0], [-s(y), 0, c(y)]])
        @ np.array([[1, 0, 0], [0, c(x), -s(x)], [0, s(x), c(x)]])
    )


def model(o):
    m = np.eye(4)
    m[:3, :3] = rotation(*o["rotation"]) @ np.diag(o["scale"])
    m[:3, 3] = o["position"]
    return m


def world(o):
    a = np.array(o["vertices"])
    return (np.c_[a, np.ones(len(a))] @ model(o).T)[:, :3]


class Camera:
    def __init__(self):
        self.yaw = -32.0
        self.pitch = 24.0
        self.zoom = 1.0
        self.pan = np.zeros(2)
        self.perspective = True

    def view(self):
        v = np.eye(4)
        v[:3, :3] = rotation(self.pitch, self.yaw, 0)
        v[2, 3] = -9
        return v

    def project(self, v, w, h):
        a = np.c_[v, np.ones(len(v))] @ self.view().T
        dist = -a[:, 2].copy()
        scale = min(w, h) * self.zoom * 1.45
        p = np.diag([scale, -scale, 1.0, 9.0])
        if self.perspective:
            p[3] = [0, 0, -1, 0]
        clip = a @ p.T
        return clip[:, :2] / np.maximum(clip[:, 3:], 0.05) + [w / 2, h / 2] + self.pan, dist
