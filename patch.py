"""Fix reused local variable 'f' in kennfeld.py for strict mypy + scipy-stubs."""

from pathlib import Path


def replace_once(path: Path, old: str, new: str) -> None:
    """Replace an exact snippet exactly once, failing loudly otherwise."""
    text = path.read_text(encoding="utf-8")
    count = text.count(old)
    if count != 1:
        raise RuntimeError(f"Expected 1 match in {path}, found {count}:\n{old}")
    path.write_text(text.replace(old, new, 1), encoding="utf-8", newline="\n")
    print(f"Patched {path}")


def main() -> None:
    """Patch kennfeld.py relative to the repository root."""
    path = (
        Path(__file__).resolve().parent
        / "custom_components"
        / "weishaupt_modbus"
        / "kennfeld"
        / "kennfeld.py"
    )

    replace_once(
        path,
        """        splines = []
        for r_idx in range(len(known_t)):
            if use_scipy and CubicSpline is not None:
                f = CubicSpline(known_x, known_y[r_idx], bc_type="natural")
            else:
                _LOGGER.warning(
                    "SciPy fallback: Using Chebyshev interpolation for: %s",
                    filepath.name,
                )
                from numpy.polynomial import Chebyshev  # noqa: PLC0415

                f = Chebyshev.fit(known_x, known_y[r_idx], deg=8)
            splines.append(f)""",
        """        splines: list[Any] = []
        for r_idx in range(len(known_t)):
            spline: Any
            if use_scipy and CubicSpline is not None:
                spline = CubicSpline(known_x, known_y[r_idx], bc_type="natural")
            else:
                _LOGGER.warning(
                    "SciPy fallback: Using Chebyshev interpolation for: %s",
                    filepath.name,
                )
                from numpy.polynomial import Chebyshev  # noqa: PLC0415

                spline = Chebyshev.fit(known_x, known_y[r_idx], deg=8)
            splines.append(spline)""",
    )

    replace_once(
        path,
        """            with filepath.open("w", encoding="utf-8") as f:
                f.write("\\n".join(lines))""",
        """            with filepath.open("w", encoding="utf-8") as file:
                file.write("\\n".join(lines))""",
    )

    print("Done.")


if __name__ == "__main__":
    main()
