"""Penanda penulisan sistem. Sama polanya dengan `clickerp_pi_core.models.util`, yang tidak bisa diimpor karena bergantung pada modul ini.

`SYSTEM` adalah objek di memori, jadi konteks dari RPC atau AI (JSON) tidak dapat memalsukannya."""
SYSTEM = object()


def system(records):
    return records.with_context(insight_system=SYSTEM)


def is_system(env):
    return env.context.get('insight_system') is SYSTEM
