import numpy as np
import pandas as pd
import matplotlib.pyplot as plt


def simulate_bess(
    soc_initial: float,
    capacity_mwh: float,
    power_max_mw: float,
    eta_charge: float,
    eta_discharge: float,
    soc_min: float,
    soc_max: float,
    power_schedule_mw: np.ndarray,
    dt_h: float = 1.0,
) -> pd.DataFrame:
    """Simula la evolución temporal del SOC de una batería.

    Convención:
    - power_schedule_mw > 0: descarga
    - power_schedule_mw < 0: carga
    """

    soc = soc_initial
    results = []

    for t, power in enumerate(power_schedule_mw):
        power = np.clip(power, -power_max_mw, power_max_mw)

        if power < 0:
            # Carga
            energy_in = -power * dt_h
            soc += (energy_in * eta_charge) / capacity_mwh

        else:
            # Descarga
            energy_out = power * dt_h
            soc -= (energy_out / eta_discharge) / capacity_mwh

        soc = np.clip(soc, soc_min, soc_max)

        results.append(
            {
                "time_h": t,
                "power_mw": power,
                "soc": soc,
            }
        )

    return pd.DataFrame(results)


if __name__ == "__main__":
    print("Modelo BESS cargado correctamente.")