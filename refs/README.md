# Reference Repositories

These are the external repos that were studied and used as references during the
Airtel AOD450 + Jio SIM unlock project. Included as git submodules.

---

## [HelloNetCraft/AOD4101ZY](https://github.com/HelloNetCraft/AOD4101ZY) ⭐ Primary Toolkit

**Used for:** The main unlock & deploy toolkit used directly on this device.

The AOD4101ZY and AOD450 share identical hardware:
- MediaTek MT6890 / T750 SoC
- OpenWrt 21.02.7 r16847-f8282da11e
- Kernel 5.4.238
- Quectel RG500L-ARS modem (MIPC/CCCI interface)

`odu.py deploy --apply` is what triggered the LAN IP mismatch (see [07-errors-and-solutions.md](../docs/07-errors-and-solutions.md)).

---

## [wpfyorg/idu-unlock](https://github.com/wpfyorg/idu-unlock) — Jio IDU6601 Unlock

**Used for:** Jio IDU6601 (indoor CPE) root access and unlock.

Covers the companion Jio router (IDU6601-REDHGCK series):
- SSH enable via web UI
- Root access
- Persistent config changes

---

## [abhigyan17/Airfiber_Unlock](https://github.com/abhigyan17/Airfiber_Unlock) — Airfiber Guides

**Used for:** Reference for Airtel Airfiber ODU/ONT unlock procedures.

Contains guides for:
- Airtel Nokia Fastmile (Airfiber)
- Generic ODU unlock approaches
- CWMP/TR-069 disable methods

---

## [sanidhyy/unlock-airtel-router](https://github.com/sanidhyy/unlock-airtel-router) — AOT5221ZY Scripts

**Used for:** Reference for Airtel AOT5221ZY/AOT5222ZY ONT router unlock (OpenSSL backup decryption).

Key findings from this repo:
- Login endpoint differs (`/cgi-bin/login_advance.cgi`) — AOD450 uses `/cgi-bin/login.cgi`
- Backup encryption key `EwhJaD44DfprDOs7OXx9jzAtLg5PKtD8` is for ONT firmware, **not** AOD450
- The `RemMagSSH.cgi` approach (from AOD4101ZY toolkit) is better for the AOD450
