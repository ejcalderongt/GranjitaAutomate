import json
from pathlib import Path
from tempfile import TemporaryDirectory

from scripts.telemetria_local import generar_resumen, registrar_evento


def main():
    with TemporaryDirectory() as folder:
        root = Path(folder)
        for serial, action, verdict, scroll in (
            ('lab-01', 'PASS_SCROLL', 'PASS', True),
            ('lab-01', 'PASS_SCROLL', 'PASS', True),
            ('lab-02', 'PASS_SCROLL', 'PASS', True),
            ('lab-02', 'FRENO_BLOQUEO', 'BLOQUEO', False),
            ('lab-03', 'ERROR_RED', None, False),
        ):
            registrar_evento(serial, action, verdict, scroll, root=root,
                             costo_estimado_usd=0.0002 if verdict else None)
        lines = (root / 'logs/actividad.log').read_text().splitlines()
        assert len(lines) == 5
        assert json.loads(lines[0])['costo_estimado_usd'] == 0.0002
        state = json.loads((root / 'data/estado_placas.json').read_text())
        assert state['lab-01']['total_scrolls_hoy'] == 2
        assert state['lab-02']['total_frenos_hoy'] == 1
        assert state['lab-03']['estado_actual'] == 'ERROR'
        report = generar_resumen(root=root).read_text()
        assert all(row in report for row in (
            '| PASS_SCROLL | 3 |', '| FRENO_BLOQUEO | 1 |', '| ERROR_RED | 1 |'))
        assert 'USD 0.00080000' in report
        print(report)


if __name__ == '__main__':
    main()
