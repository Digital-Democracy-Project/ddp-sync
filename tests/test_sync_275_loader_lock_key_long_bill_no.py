"""SYNC-275: the loader's lock key folds a long `bill_no=` list, exactly as ddp-open-states' derive_scrape_key does.

ddp-sync mirrors the collector's key because the state's `_import_lock` object is named by it (`_release_stopped_run_lock`
must name the same object cloud_loader.py took). The golden table below is the SAME table as in ddp-open-states'
test_cloud_collector.py: the short keys are what main produced before SYNC-275 (unchanged), the long ones the folded form.
"""

from __future__ import annotations

import re
import subprocess
import sys
from unittest.mock import patch

import pytest

from ddp_sync.pipelines import cloud_scrape_trigger as cst
from ddp_sync.pipelines import inflight_fargate_jobs

# ---- SYNC-275 golden table: IDENTICAL in ddp-open-states (test_cloud_collector.py) and ddp-sync
# (tests/test_sync_275_loader_lock_key_long_bill_no.py). A key is `<source>` + the command's `key=value` words as the
# collector receives them. The short rows are what origin/main produced before SYNC-275, byte for byte (resume records
# and the S3 memory of runs in flight use them); the long rows are the new folded form. Change both files together.
_MI_254 = (
    "HB4001,HB4002,HB4003,HB4004,HB4007,HB4010,HB4011,HB4012,HB4013,HB4014,HB4017,HB4018,"
    "HB4023,HB4024,HB4025,HB4026,HB4027,HB4028,HB4029,HB4032,HB4033,HB4034,HB4039,HB4042,"
    "HB4044,HB4045,HB4046,HB4047,HB4048,HB4052,HB4053,HB4060,HB4062,HB4063,HB4064,HB4065,"
    "HB4066,HB4071,HB4072,HB4073,HB4076,HB4077,HB4078,HB4079,HB4080,HB4081,HB4089,HB4090,"
    "HB4098,HB4099,HB4100,HB4101,HB4103,HB4104,HB4105,HB4107,HB4108,HB4113,HB4114,HB4115,"
    "HB4116,HB4118,HB4122,HB4124,HB4125,HB4126,HB4127,HB4128,HB4129,HB4135,HB4136,HB4141,"
    "HB4145,HB4147,HB4149,HB4150,HB4151,HB4153,HB4154,HB4156,HB4157,HB4158,HB4159,HB4160,"
    "HB4161,HB4162,HB4170,HB4178,HB4179,HB4180,HB4181,HB4182,HB4183,HB4184,HB4185,HB4186,"
    "HB4187,HB4189,HB4192,HB4195,HB4201,HB4203,HB4207,HB4208,HB4214,HB4218,HB4219,HB4220,"
    "HB4221,HB4222,HB4223,HB4225,HB4226,HB4229,HB4230,HB4233,HB4234,HB4235,HB4238,HB4239,"
    "HB4240,HB4241,HB4242,HB4245,HB4246,HB4255,HB4256,HB4257,HB4258,HB4259,HB4260,HB4261,"
    "HB4262,HB4263,HB4265,HB4267,HB4276,HB4277,HB4279,HB4282,HB4283,HB4284,HB4285,HB4287,"
    "HB4288,HB4301,HB4302,HB4303,HB4306,HB4307,HB4309,HB4314,HB4315,HB4328,HB4338,HB4339,"
    "HB4340,HB4341,HB4342,HB4343,HB4344,HB4345,HB4346,HB4347,HB4349,HB4350,HB4351,HB4352,"
    "HB4353,HB4354,HB4355,HB4356,HB4358,HB4359,HB4361,HB4362,HB4367,HB4369,HB4375,HB4376,"
    "HB4380,HB4390,HB4391,HB4392,HB4394,HB4395,HB4396,HB4397,HB4398,HB4401,HB4402,HB4403,"
    "HB4408,HB4412,HB4413,HB4414,HB4415,HB4417,HB4418,HB4419,HB4420,HB4421,HB4422,HB4426,"
    "HB4427,HB4434,HB4445,HB4464,HB4466,HB4467,HB4468,HB4469,HB4470,HB4471,HB4481,HB4482,"
    "HB4483,HB4484,HB4486,HB4492,HB4493,HB4506,HB4509,HB4515,HB4517,HB4518,HB4522,HB4523,"
    "HB4524,HB4530,HB4539,HB4540,HB4543,HB4549,HB4551,HB4556,HB4557,HB4572,HB4576,HB4577,"
    "HB4578,HB4579,HB4580,HB4582,HB4583,HB4584,HB4591,HB4593,HB4594,HB4595,HB4596,HB4598,"
    "HB4599,HB4602"
)
_BILLS = _MI_254.split(",")


def _bills(n):
    return ",".join(_BILLS[:n])


_MI = "session=2025-2026 bill_no="
GOLDEN_KEYS = [
    ("fl", "session=2026", "fl_2026"),
    ("ut", "session=2025S2", "ut_2025S2"),
    ("wa", "", "wa"),
    ("usa", "session=119 chamber=lower", "usa_119_lower"),
    ("usa", "chamber=upper session=119", "usa_119_upper"),
    ("ak", "session=34 bill_no=SB21", "ak_34_SB21"),
    ("mi", _MI + "HB4001", "mi_2025-2026_HB4001"),
    ("mi", _MI + "HB4001,HB4002", "mi_2025-2026_HB4001,HB4002"),
    ("mi", "session=2025-2026 bill_no=HB4001,SB21 start=2026-01-01", "mi_2025-2026_HB4001,SB21_2026-01-01"),
    ("mi", _MI + _bills(30), "mi_2025-2026_" + _bills(30)),  # 222 characters: unchanged
    ("mi", _MI + _bills(32), "mi_2025-2026_HB4001-HB4060-n32-88fed4399400"),
    ("mi", _MI + _bills(64), "mi_2025-2026_HB4001-HB4124-n64-2e323305d54e"),
    ("mi", _MI + _MI_254, "mi_2025-2026_HB4001-HB4602-n254-a356cc954e53"),
    ("mi", _MI + ",".join(reversed(_BILLS)), "mi_2025-2026_HB4602-HB4001-n254-45b1bbfdd390"),
]


@pytest.mark.parametrize(("source", "arg", "expected"), GOLDEN_KEYS)
def test_golden_keys_equal_the_collectors(source, arg, expected):
    assert cst.loader_lock_key(source, arg or None) == expected
    assert cst.loader_lock_key(source, arg) == expected


@pytest.mark.parametrize("n", [1, 30, 64, 254])
def test_every_name_built_from_the_key_fits(n):
    key = cst.loader_lock_key("mi", _MI + _bills(n))
    assert len(f"{key}.ts.pending.fetch.1234567".encode()) < 255
    assert len(f"a-realistic-memory-prefix-of-about-forty/mi/{key}/{key}.imported".encode()) < 1024
    assert len(f"a-realistic-memory-prefix-of-about-forty/mi/{key}/_import_lock".encode()) < 1024


def test_the_hash_is_the_sha256_of_the_exact_value():
    import hashlib
    digest = hashlib.sha256(_MI_254.encode("utf-8")).hexdigest()[:12]
    assert cst.loader_lock_key("mi", _MI + _MI_254).endswith(f"-n254-{digest}")


def test_a_different_list_or_order_is_a_different_key():
    assert cst.loader_lock_key("mi", _MI + _bills(253)) != cst.loader_lock_key("mi", _MI + _bills(254))
    assert cst.loader_lock_key("mi", _MI + ",".join(reversed(_BILLS))) != cst.loader_lock_key("mi", _MI + _MI_254)


def test_the_key_is_the_same_in_another_process_with_another_hash_seed():
    code = ("import sys; from ddp_sync.pipelines import cloud_scrape_trigger as c; "
            "print(c.loader_lock_key('mi', 'session=2025-2026 bill_no=' + sys.argv[1]))")
    import os
    outs = {subprocess.run([sys.executable, "-c", code, _MI_254], capture_output=True, text=True, check=False,
                           env={**os.environ, "PYTHONHASHSEED": seed}).stdout.strip() for seed in ("0", "1", "random")}
    assert outs == {"mi_2025-2026_HB4001-HB4602-n254-a356cc954e53"}


def test_the_threshold_is_exact_230_stays_231_folds():
    def arg_with_key_length(n):
        base = "mi_2025-2026_"
        value = ",".join(["HB4001"] * ((n - len(base)) // 7))
        value += "X" * (n - len(base) - len(value))
        return "session=2025-2026 bill_no=" + value, base + value
    arg, plain = arg_with_key_length(230)
    assert len(plain) == 230 and cst.loader_lock_key("mi", arg) == plain
    arg, plain = arg_with_key_length(231)
    assert len(plain) == 231 and cst.loader_lock_key("mi", arg) != plain and len(cst.loader_lock_key("mi", arg)) < 60


def test_only_bill_no_is_folded():
    long_other = "x" * 400
    assert cst.loader_lock_key("mi", f"session=2025-2026 chamber={long_other}") == "mi_2025-2026_" + long_other
    assert cst.loader_lock_key("mi", f"session=2025-2026 bill_no={_MI_254} chamber=lower") == \
        "mi_2025-2026_HB4001-HB4602-n254-a356cc954e53_lower"


def test_the_lock_key_and_the_log_label_agree_for_the_same_entry():
    """The label (`<jurisdiction> <session_arg>`) is the whole entry, the lock key its folded form: the key is derived
    from the same string the label shows, so a person can find one from the other by the count and the first and last bill."""
    arg = _MI + _MI_254
    label = f"mi {arg}"
    key = cst.loader_lock_key("mi", arg)
    first, last, count = re.search(r"_([^-_]+)-([^-_]+)-n(\d+)-[0-9a-f]{12}$", key).groups()
    assert (first, last, int(count)) == ("HB4001", "HB4602", 254)
    assert label.count(",") + 1 == 254 and f"bill_no={first}," in label and label.endswith(last)


class _FakeRedis:
    def __init__(self):
        self.h = {}

    def hset(self, key, field, value):
        self.h.setdefault(key, {})[field] = value

    def hgetall(self, key):
        return dict(self.h.get(key, {}))


def test_the_resume_record_round_trips_a_long_entry_and_gives_the_same_key():
    """An in-flight record stores the whole entry (a hash value of about 1.8 KB) and the resume reads it back as is;
    the lock key derived after the round trip is the one derived before."""
    entry = "session=2025-2026 bill_no=" + _MI_254
    with patch.object(inflight_fargate_jobs, "_client", _FakeRedis()):
        inflight_fargate_jobs.record_started("mi-0123456789ab", "mi", entry, "arn:task/1", {}, "/root",
                                             remaining_sessions=[entry, "session=2025-2026 bill_no=HB1,HB2"])
        record = inflight_fargate_jobs.list_inflight()["mi-0123456789ab"]
    assert record["session_arg"] == entry
    assert record["remaining_sessions"][0] == entry
    assert cst.loader_lock_key("mi", record["session_arg"]) == "mi_2025-2026_HB4001-HB4602-n254-a356cc954e53"
    assert cst.loader_lock_key("mi", record["remaining_sessions"][1]) == "mi_2025-2026_HB1,HB2"


def test_the_limit_counts_bytes_not_characters():
    value = "\u00e9" * 120
    key = cst.loader_lock_key("mi", "session=2025-2026 bill_no=" + value)
    assert len(key) < 80
