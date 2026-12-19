from pathlib import Path

QUALITY_SCALE_PATH = Path("custom_components/weishaupt_modbus/quality_scale.yaml")

QUALITY_SCALE_CONTENT = """\
rules:
  # Bronze
  action-setup:
    status: exempt
    comment: Integration does not register any custom service actions.
  appropriate-polling: done
  brands: done
  common-modules: done
  config-flow: done
  config-flow-test-coverage: done
  dependency-transparency:
    status: done
    comment: >-
      Runtime dependencies are declared in manifest.json. probatio is provided
      by Home Assistant Core, and numpy/scipy are optional development tools
      used only to compile Kennfeld curves.
  docs-actions:
    status: exempt
    comment: Integration does not register any custom service actions.
  docs-high-level-description: done
  docs-installation-instructions: done
  docs-removal-instructions: done
  entity-event-setup: done
  entity-unique-id: done
  has-entity-name: done
  runtime-data: done
  test-before-configure:
    status: done
    comment: >-
      Modbus TCP connectivity is verified before creating or updating an entry;
      WebIF support is experimental.
  test-before-setup: done
  unique-config-flow: done

  # Silver
  action-exceptions: done
  config-entry-unloading: done
  docs-configuration-parameters: done
  docs-troubleshooting: done
  entity-unavailable: done
  integration-owner: done
  log-when-unavailable: done
  parallel-updates: done
  reauthentication-flow:
    status: exempt
    comment: >-
      Modbus TCP does not use authentication; WebIF support is experimental.
  test-coverage:
    status: done
    comment: >-
      Integration code maintains >95% coverage. Experimental webif and
      weishaupt_modbus_client (intended as a separate package) are excluded
      in pyproject.toml.

  # Gold
  devices: done
  diagnostics: done
  discovery:
    status: exempt
    comment: >-
      Weishaupt heat pumps do not advertise a discoverable mDNS, SSDP, or DHCP
      signature.
  discovery-update-info:
    status: exempt
    comment: Discovery is not supported by the hardware.
  docs-data-update: done
  docs-examples: done
  docs-known-limitations: done
  docs-supported-devices: done
  docs-use-cases: done
  dynamic-devices:
    status: exempt
    comment: >-
      Sub-devices depend on config entry options and are reconciled on setup
      and reconfigure.
  entity-category: done
  entity-device-class: done
  entity-disabled-by-default: done
  entity-translations: done
  exception-translations: done
  icon-translations: done
  reconfiguration-flow: done
  repair-issues: done
  stale-devices: done

  # Platinum
  async-dependency: done
  inject-websession:
    status: todo
    comment: >-
      Experimental WebifConnection does not yet accept an injected Home
      Assistant aiohttp.ClientSession.
  strict-typing: done
"""


def main() -> None:
    QUALITY_SCALE_PATH.write_text(
        QUALITY_SCALE_CONTENT,
        encoding="utf-8",
        newline="\n",
    )
    print(f"Wrote {QUALITY_SCALE_PATH}")


if __name__ == "__main__":
    main()
