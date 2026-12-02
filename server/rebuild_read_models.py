"""Explicitly rebuild display aggregates after changing synthetic telemetry."""
import authorization
from simulation import runtime as rt
from read_models import prepare

if __name__=='__main__':
    authorization.initialize()
    with rt.LOCK,rt.connection() as c:prepare(c,rebuild=True)
    print('Display aggregates rebuilt; read-model version changed and caches will miss.')
