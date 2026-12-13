import math

import numpy as np
import pytest
from scipy.spatial.transform import Rotation

from adaptive_grasping.bonds import Bonds, Network, pole_shortening
from adaptive_grasping.mechanics import (
    ConstitutiveParameters,
    KelvinSLS,
    WorkpieceState,
)


def test_m1_m3_m4():
    scalar = KelvinSLS(1000, 0.05, ConstitutiveParameters(1, 0.2, 0, 2, 0.1))
    for gamma in (0, 1):
        law = Bonds(1000, gamma, 0.2, 0)
        b = 0.0
        for i in range(201):
            t = i * 0.001
            f = law.force(0.002, b, 0)
            if i in (0, 100, 200):
                print("M1/3", gamma, t, b, f)
            if gamma:
                assert abs(b - 0.001 * (1 - math.exp(-10 * t))) < 1e-14
                assert abs(f - (1 + math.exp(-10 * t))) < 1e-12
                assert (
                    abs(f - scalar.at_compression(WorkpieceState(), 0.002, t).force)
                    < 1e-12
                )
            else:
                assert b == 0 and f == 2
            b = law.advance(0.002, b, 0.001)


def test_m2():
    for gamma in (1.0, 0.3, 2.0):
        law = Bonds(1000, gamma, 0.2, 0)
        s = 0.002
        b = 0.0
        for _ in range(200):
            u = law.energy(s, b)
            rate = -1000 / (gamma * 0.2) * (gamma * (s - b) - b) ** 2
            h = 1e-6
            est = (law.energy(s, law.advance(s, b, 2 * h)) - u) / (2 * h)
            mid = law.advance(s, b, h)
            expected = -1000 / (gamma * 0.2) * (gamma * (s - mid) - mid) ** 2
            assert abs(est - expected) < 2e-10 and rate <= 0
            b = law.advance(s, b, 0.001)
            assert law.energy(s, b) <= u
    for args in [(0, 1, 0.2, 0), (1, -1, 0.2, 0), (1, 1, 0, 0), (1, 1, 0.2, -1)]:
        with pytest.raises(ValueError):
            Bonds(*args)


def test_m6():
    xyz = np.vstack([np.diag([0.03, 0.025, 0.02]), -np.diag([0.03, 0.025, 0.02])])
    net = Network(xyz, np.array(np.triu_indices(6, 1)).T, 1000.0, 1.0, 0.2, 0.25)
    for scale in (1.0, 0.96):
        points = xyz * [1, scale, 1]
        for moved in [
            points + [1, 2, 3],
            Rotation.from_rotvec([0.3, 0.5, 0.9]).apply(points),
        ]:
            delta = pole_shortening(moved, net.poles, 0.05)
            print("M6", scale, delta)
            assert abs(delta - (1 - scale) * 0.05) < 1e-14


def test_rotated_free_network_calibration():
    # A rotated pole load also projects onto null rotations. Independent
    # reference keeps only the 12 deforming modes of this rigid six-node frame.
    xyz = np.vstack([np.diag([0.03, 0.025, 0.02]), -np.diag([0.03, 0.025, 0.02])])
    xyz = Rotation.from_rotvec([0, 0, -0.01609]).apply(xyz)
    edges = np.array(np.triu_indices(6, 1)).T
    left, right = edges.T
    axis = xyz[right] - xyz[left]
    axis /= np.linalg.norm(axis, axis=1)[:, None]
    B = ((np.eye(6)[right] - np.eye(6)[left])[:, :, None] * axis[:, None, :]).reshape(
        -1, 18
    )
    w, v = np.linalg.eigh(B.T @ B)
    f = np.zeros(18)
    f[4], f[13] = -1, 1
    assert np.linalg.norm(v[:, :6].T @ f) > 0.001
    ref = 500 * np.sum((v[:, 6:].T @ f) ** 2 / w[6:])
    for shift in (0, 1e-5):
        net = Network(xyz + shift, edges, 500, 1, 0.2, 0.25)
        assert net.law.k == pytest.approx(ref, rel=1e-12)
    with pytest.raises(ValueError, match="six rigid"):
        Network(xyz, edges[:10], 500, 1, 0.2, 0.25)
