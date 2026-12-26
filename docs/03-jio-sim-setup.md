# Jio SIM Setup

## Is There a Carrier Lock?

**No.** The Airtel AOD450 / Zyxel NR7002 does NOT have a hardware SIM lock. The modem uses
a software PLMN lock (`mtkSetPLMNLock`) managed by the `cm` process via AT commands. The
AOD4101ZY toolkit neutralizes this lock at boot.

---

## Supported Frequencies

| Band | Technology | Jio India |
|------|-----------|-----------|
| B3 (1800 MHz) | 4G LTE | ✅ |
| B40 (2300 MHz) | 4G LTE | ✅ |
| B78 (3500 MHz) | 5G NR | ✅ |
| n78 (3500 MHz) | 5G NR SA | ✅ |

---

## Jio APN Settings

| Field | Value |
|-------|-------|
| APN | `jionet` |
| PDP type | IPv6 (Jio is IPv6-only on cellular) |
| Auth type | None |
| PLMN | 405869 |

---

## Auto-Provisioning

The toolkit uses:
```bash
mipc_wan_cli --apn_provision_by_sim
```
This reads the SIM's PLMN and auto-provisions the correct APN. For Jio (PLMN 405869) it returns:
```json
{"apn":"jionet","plmn":"405869","ip_type":2}
```

---

## Jio Network Architecture

Jio 5G is **IPv6-only** on the cellular bearer. IPv4 is provided via **464XLAT**:

```
Device ─► CLAT (192.0.0.1) ─► PLAT (Jio network) ─► IPv4 internet
Device ─► ccmni1 (2409:40f4::/32) ─────────────────► IPv6 internet
```

After the toolkit deploys:
- `ccmni1` gets a Jio IPv6 address (`2409:40f4:xxxx:xxxx:8000::/64`)
- `464-clatd` interface gets `192.0.0.1/32` (the CLAT client address)
- Default IPv4 route: `default dev 464-clatd src 192.0.0.1`
- Default IPv6 route: `default via fe80::... dev ccmni1 proto ra`

---

## Manual Data Call (if needed)

```bash
ssh admin@192.168.10.1

# Check SIM status
mipc_wan_cli --show_sim_status

# Check registration
mipc_wan_cli --at_cmd AT+CEREG?    # 4G LTE
mipc_wan_cli --at_cmd AT+C5GREG?   # 5G NR

# Force radio ON
mipc_wan_cli --nw_radio_state_set 1
mipc_wan_cli --at_cmd AT+CFUN=1

# Activate data call
mipc_wan_cli --data_call_act '{"apn":"jionet","ip_type":3,"roaming_type":3,"auth_type":0,"username":"","password":"","bearer_bitmask":"0xfffdffff","mtu":1500,"mode":1}'
```

---

## Verifying Internet

```bash
# IPv4 via CLAT
ping -c 3 8.8.8.8

# IPv6 native
ping6 -c 3 2606:4700:4700::1111

# Check interfaces
ip addr show dev ccmni1    # Should have 2409:... IPv6
ip addr show dev 464-clatd # Should have 192.0.0.1
```

---

## RAT Mode Control

```bash
# Check current RAT
mipc_wan_cli --nw_get_rat

# Set to Auto 4G/5G (recommended)
mipc_wan_cli --nw_set_rat 19

# Set to 5G NR only
mipc_wan_cli --nw_set_rat 11

# Set to 4G LTE only
mipc_wan_cli --nw_set_rat 3
```
