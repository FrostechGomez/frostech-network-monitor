"""Names people recognise instead of the vendor's legal name."""

import pytest

from fnm.brands import cryptic, friendly_name, short_brand
from fnm.notify.messages import device_label


@pytest.mark.parametrize("vendor, brand", [
    ("GD Midea Air-Conditioning Equipment Co.,Ltd.", "Midea"),
    ("Shenzhen Intellirocks Tech. Co. Ltd.", "Govee"),
    ("Zhejiang Dahua Technology Co., Ltd.", "Dahua"),
    ("Fiberhome Telecommunication Technologies Co.,LTD", "Fiberhome"),
    ("ASUSTek COMPUTER INC.", "ASUS"),
    ("Sagemcom Broadband SAS", "Sagemcom"),
    ("NEUTRONIK e.K.", "Neutronik"),
    ("Raith GmbH", "Raith"),
    ("Dorsett Technologies Inc", "Dorsett"),
    ("GSD VIET NAM TECHNOLOGY COMPANY LIMITED", "GSD"),
    ("Texas Instruments", "Texas Instruments"),
])
def test_short_brand(vendor, brand):
    assert short_brand(vendor) == brand


@pytest.mark.parametrize("value", [None, "", "Linux UPnP IGD Project", "WEB SERVICE", "Co., Ltd."])
def test_short_brand_is_none_when_it_names_no_maker(value):
    assert short_brand(value) is None


def test_serial_like_host_names_are_cryptic():
    assert cryptic("HB8C_BK2653244_EZVIZ") and cryptic("M393-50-5B-62") and cryptic("FR0573CHG0M3Z")
    assert cryptic("28:6d:da:d5:52:78")
    assert not cryptic("iPhone-18PM-Frostech") and not cryptic("PS5-BD5062") and not cryptic("ln_sta")


def test_friendly_name_order():
    midea = {"vendor": "GD Midea Air-Conditioning Equipment Co.,Ltd."}
    assert friendly_name(midea, "Domótica") == "Domótica Midea"
    assert friendly_name({**midea, "name": "Aire del salón"}, "Domótica") == "Aire del salón"
    assert friendly_name({**midea, "hostname": "midea-ac"}, "Domótica") == "midea-ac"
    # A serial-like host name loses to «<what> <brand>», but beats nothing at all.
    ezviz = {"hostname": "HB8C_BK2653244_EZVIZ", "vendor": "Hangzhou Ezviz Software Co.,Ltd."}
    assert friendly_name(ezviz, "Cámara") == "Cámara EZVIZ"
    assert friendly_name({"hostname": "M393-50-5B-62"}, None) == "M393-50-5B-62"
    assert friendly_name({"web_title": "WEB SERVICE", "vendor": "Zhejiang Dahua Technology Co., Ltd."}, "Cámara") == "Cámara Dahua"
    assert friendly_name({}, None) is None


def test_alerts_use_the_same_name():
    dev = {"vendor": "Zhejiang Dahua Technology Co., Ltd.", "category": "camera", "mac": "38:af:29:ae:63:74"}
    assert device_label(dev, "es") == "Cámara Dahua"
    assert device_label(dev, "en") == "Dahua camera"
    assert device_label({**dev, "category": "nas", "vendor": "IceWhale Technology"}, "en") == "ZimaOS NAS"
    assert device_label({"mac": "aa:bb:cc:dd:ee:ff", "category": "unknown"}, "es") == "aa:bb:cc:dd:ee:ff"
