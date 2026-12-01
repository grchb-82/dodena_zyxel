"""Human-readable display values; never alter numeric measurement units."""
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP, localcontext

FORMATTED_UNITS = frozenset({'s', 'B', 'MB', 'Mbit/s'})


def _number(value):
    if isinstance(value, bool) or value is None:
        return None
    try:
        number = Decimal(str(value))
    except (InvalidOperation, ValueError, TypeError):
        return None
    return number if number.is_finite() and number >= 0 else None


def format_duration(value):
    number = _number(value)
    if number is None:
        return None
    seconds = int(number)
    if seconds >= 365 * 86400:
        units = ((365 * 86400, 'y'), (7 * 86400, 'w'), (86400, 'd'))
    elif seconds >= 7 * 86400:
        units = ((7 * 86400, 'w'), (86400, 'd'), (3600, 'h'))
    elif seconds >= 86400:
        units = ((86400, 'd'), (3600, 'h'), (60, 'min'))
    elif seconds >= 3600:
        units = ((3600, 'h'), (60, 'min'))
    elif seconds >= 60:
        units = ((60, 'min'), (1, 'sek'))
    else:
        units = ((1, 'sek'),)
    parts = []
    for divisor, suffix in units:
        count, seconds = divmod(seconds, divisor)
        if count:
            parts.append(f'{count}{suffix}')
    return ''.join(parts) or '0sek'


def _scaled(value, units, factor, decimal_separator):
    number = _number(value)
    if number is None:
        return None
    with localcontext() as ctx:
        ctx.prec = max(40, number.adjusted() + 20)
        number *= factor
        index = 0
        while number >= 1000 and index < len(units) - 1:
            number /= 1000
            index += 1
        # Promote a value rounded across a unit boundary (999.999 kB -> 1 MB).
        rounded = number.quantize(Decimal('0.01'), rounding=ROUND_HALF_UP)
        if rounded >= 1000 and index < len(units) - 1:
            rounded = (number / 1000).quantize(Decimal('0.01'), rounding=ROUND_HALF_UP)
            index += 1
        # Avoid displaying a nonzero rate as zero at the smallest unit.
        if number > 0 and rounded == 0:
            return f'<0{decimal_separator}01 {units[index]}'
        text = format(rounded, 'f').rstrip('0').rstrip('.')
        return f'{text.replace(".", decimal_separator)} {units[index]}'


def format_value(value, unit, decimal_separator=','):
    """Format native AP values using decimal SI units, not binary prefixes."""
    if unit == 's':
        return format_duration(value)
    if unit in ('B', 'MB'):
        return _scaled(value, ('B', 'kB', 'MB', 'GB', 'TB', 'PB', 'EB'),
                       1000000 if unit == 'MB' else 1, decimal_separator)
    if unit == 'Mbit/s':
        return _scaled(value, ('bit/s', 'kbit/s', 'Mbit/s', 'Gbit/s', 'Tbit/s', 'Pbit/s'),
                       1000000, decimal_separator)
    return None
