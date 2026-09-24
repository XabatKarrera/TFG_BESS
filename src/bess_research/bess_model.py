import numpy as np
import pandas as pd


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
    - power_schedule_mw > 0: descarga (potencia entregada a la red)
    - power_schedule_mw < 0: carga (potencia absorbida de la red)

    En cada paso, la potencia solicitada se limita primero a la potencia
    nominal y después a la que el SOC admite, de modo que el balance de
    energía se cumple siempre:

        E[t+1] = E[t] + eta_charge * P_carga * dt - P_descarga / eta_discharge * dt

    Columnas devueltas:
    - time_h: paso temporal
    - power_request_mw: potencia solicitada
    - power_mw: potencia realmente intercambiada con la red
    - soc: estado de carga al final del paso (p.u.)
    - energy_mwh: energía almacenada al final del paso
    """
    if not 0 < eta_charge <= 1 or not 0 < eta_discharge <= 1:
        raise ValueError("Las eficiencias deben estar en (0, 1].")
    if not 0 <= soc_min <= soc_initial <= soc_max <= 1:
        raise ValueError("Se requiere 0 <= soc_min <= soc_initial <= soc_max <= 1.")
    if capacity_mwh <= 0 or power_max_mw < 0 or dt_h <= 0:
        raise ValueError("capacity_mwh y dt_h deben ser > 0 y power_max_mw >= 0.")

    soc = soc_initial
    results = []

    for t, requested in enumerate(np.asarray(power_schedule_mw, dtype=float)):
        power = float(np.clip(requested, -power_max_mw, power_max_mw))

        if power < 0:
            # Carga: limitada por el hueco hasta soc_max
            p_max_soc = (soc_max - soc) * capacity_mwh / (eta_charge * dt_h)
            power = -min(-power, p_max_soc)
            soc += (-power * dt_h * eta_charge) / capacity_mwh
        else:
            # Descarga: limitada por la energía disponible sobre soc_min
            p_max_soc = (soc - soc_min) * capacity_mwh * eta_discharge / dt_h
            power = min(power, p_max_soc)
            soc -= (power * dt_h / eta_discharge) / capacity_mwh

        # Solo corrige errores de redondeo; no altera el balance
        soc = float(np.clip(soc, soc_min, soc_max))

        results.append(
            {
                "time_h": t,
                "power_request_mw": float(requested),
                "power_mw": power,
                "soc": soc,
                "energy_mwh": soc * capacity_mwh,
            }
        )

    return pd.DataFrame(results)


if __name__ == "__main__":
    print("Modelo BESS cargado correctamente.")
