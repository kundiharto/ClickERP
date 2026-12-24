"""Angka dan lama waktu dalam penulisan Indonesia."""


def number(value, digits=0):
    text = f'{value:,.{digits}f}'
    return text.replace(',', '_').replace('.', ',').replace('_', '.')


def duration(seconds):
    if seconds is None:
        return 'Tidak tersedia'
    minutes = round(seconds / 60)
    hours, minutes = divmod(minutes, 60)
    return f'{number(hours)} j {minutes} m' if hours and minutes else f'{number(hours)} jam' if hours else f'{minutes} menit'
