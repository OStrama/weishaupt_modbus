"""Weishaupt IO register models."""

from modbus_connection.model import integer

from .component import WeishauptComponent


class IOInput(WeishauptComponent):
    """Weishaupt IO input registers."""

    register_space = "input"

    sg_ready_1 = integer(35101, signed=False)
    """SG-Ready input 1."""

    sg_ready_2 = integer(35102, signed=False)
    """SG-Ready input 2."""

    output_h1_2 = integer(35103, signed=False)
    """H1.2 output status."""

    output_h1_3 = integer(35104, signed=False)
    """H1.3 output status."""

    output_h1_4 = integer(35105, signed=False)
    """H1.4 output status."""

    output_h1_5 = integer(35106, signed=False)
    """H1.5 output status."""

    input_de1 = integer(35107, signed=False)
    """DE1 input status."""

    input_de2 = integer(35108, signed=False)
    """DE2 input status."""


class IOConfig(WeishauptComponent):
    """Weishaupt IO configuration registers."""

    register_space = "holding"

    sg_ready_1 = integer(
        45101,
        signed=False,
        writable=True,
    )
    """SG-Ready input 1 configuration."""

    sg_ready_2 = integer(
        45102,
        signed=False,
        writable=True,
    )
    """SG-Ready input 2 configuration."""

    output_h1_2 = integer(
        45103,
        signed=False,
        writable=True,
    )
    """H1.2 output configuration."""

    output_h1_3 = integer(
        45104,
        signed=False,
        writable=True,
    )
    """H1.3 output configuration."""

    output_h1_4 = integer(
        45105,
        signed=False,
        writable=True,
    )
    """H1.4 output configuration."""

    output_h1_5 = integer(
        45106,
        signed=False,
        writable=True,
    )
    """H1.5 output configuration."""

    input_de1 = integer(
        45107,
        signed=False,
        writable=True,
    )
    """DE1 input configuration."""

    input_de2 = integer(
        45108,
        signed=False,
        writable=True,
    )
    """DE2 input configuration."""
