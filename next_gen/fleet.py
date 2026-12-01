"""Canonical authored vehicle roster, shared by the staging and native runners."""
import argparse

VEHICLES = {"gt": "APEX-GT-RC3", "monoposto-2012": "APEX-2012-C02",
            "monoposto-moderno": "APEX-MODERNO-M01", "endurance": "APEX-ENDURANCE-E04"}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("format", choices=("pairs", "names"))
    args = parser.parse_args()
    if args.format == "pairs":
        print(" ".join(f"{key}:{value}" for key, value in VEHICLES.items()))
    else:
        print(" ".join(VEHICLES))


if __name__ == "__main__":
    main()
