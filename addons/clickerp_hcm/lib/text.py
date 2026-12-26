def plain(number, digits=2):
    """1.80 → "1,8". Angka di dalam kalimat memakai koma, tanpa nol di belakang."""
    text = f'{number:.{digits}f}'
    return (text.rstrip('0').rstrip('.') if digits else text).replace('.', ',')
