"""CLI Script to convert .wpt waypoint files to OpenAir airspace zone format."""

import logging
from pathlib import Path

# Helper: Convert decimal degrees to OpenAir DMS format
LOGGER = logging.getLogger("convert_wpt_to_openair")
logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")


# Helper: Convert decimal degrees to OpenAir DMS format
def decimal_to_dms(deg, is_lat):
    direction = ("N" if deg >= 0 else "S") if is_lat else ("E" if deg >= 0 else "W")
    deg = abs(deg)
    d = int(deg)
    m = int((deg - d) * 60)
    s = int(((deg - d) * 60 - m) * 60)
    return f"{d:02d}:{m:02d}:{s:02d} {direction}"


# Parse .wpt file and convert to OpenAir TXT


def convert_wpt_file_to_openair_zone(
    wpt_path: Path, zone_name: str = "CustomZoneName", height_msl_m: int = 457
):
    LOGGER.info(f"Reading input file: {wpt_path}")
    try:
        lines = wpt_path.read_text(encoding="utf-8").splitlines()
    except Exception as e:
        LOGGER.error(f"Failed to read input file {wpt_path}: {e}")
        return None
    if not lines or all(
        not line.strip() or line.strip().startswith("#") for line in lines
    ):
        LOGGER.warning(
            f"Input file {wpt_path} is empty or contains no waypoints. Skipping output."
        )
        return None
    waypoints = []
    for idx, line in enumerate(lines):
        if line.startswith("#") or not line.strip() or line.startswith("$"):
            continue
        parts = line.split()
        if len(parts) < 8:
            LOGGER.warning(f"Line {idx + 1} malformed: {line.strip()}")
            continue
        name = parts[0]
        try:
            lat_sign = 1 if parts[1] == "N" else -1
            lat_deg = int(parts[2])
            lat_min = int(parts[3])
            lat_sec = float(parts[4])
            lat = lat_sign * (lat_deg + lat_min / 60 + lat_sec / 3600)
            lon_sign = 1 if parts[5] == "E" else -1
            lon_deg = int(parts[6])
            lon_min = int(parts[7])
            lon_sec = float(parts[8])
            lon = lon_sign * (lon_deg + lon_min / 60 + lon_sec / 3600)
        except Exception as e:
            LOGGER.warning(
                f"Line {idx + 1} has invalid coordinates: {line.strip()} ({e})"
            )
            continue
        waypoints.append((name, lat, lon))
    if not waypoints:
        LOGGER.warning(f"No valid waypoints found in {wpt_path}. Skipping output.")
        return None
    out_lines = [
        "AC R",
        "AY R",
        f"AN {zone_name}",
        f"AH {height_msl_m}m AMSL",
        "AL GND",
        "",
    ]
    for lat, lon in [(lat, lon) for _, lat, lon in waypoints]:
        out_lines.append(f"DP {decimal_to_dms(lat, True)} {decimal_to_dms(lon, False)}")
    if waypoints:
        first_lat, first_lon = waypoints[0][1], waypoints[0][2]
        out_lines.append(
            f"DP {decimal_to_dms(first_lat, True)} {decimal_to_dms(first_lon, False)}"
        )
    return "\n".join(out_lines)


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(
        description="Batch convert WPT files in a directory to a single OpenAir file."
    )
    parser.add_argument(
        "--input-dir",
        type=str,
        required=True,
        help="Input directory containing .wpt files",
    )
    parser.add_argument(
        "--height-msl-m", type=int, default=457, help="Upper height MSL in meters"
    )
    parser.add_argument(
        "--output",
        type=str,
        default="zone.txt",
        help="Output OpenAir TXT file",
    )
    args = parser.parse_args()
    input_dir = Path(args.input_dir)
    out_file = Path(args.output)
    height_msl_m = args.height_msl_m

    all_zones = []
    for wpt_file in sorted(input_dir.glob("*.wpt")):
        zone_name = wpt_file.stem
        zone_txt = convert_wpt_file_to_openair_zone(
            wpt_file, zone_name=zone_name, height_msl_m=height_msl_m
        )
        if zone_txt:
            all_zones.append(zone_txt)

    if all_zones:
        try:
            all_zones = [
                "*VERSION: 2.0",
                "*WRITTEN_BY: Josh.K. RDG-EV",
            ] + all_zones  # Ensure all_zones is a list
            out_file.write_text("\n\n".join(all_zones), encoding="utf-8")
            LOGGER.info(f"Successfully wrote {len(all_zones)} zones to {out_file}")
        except Exception as e:
            LOGGER.error(f"Failed to write output file {out_file}: {e}")
    else:
        LOGGER.warning("No valid zones found. Output file not written.")
