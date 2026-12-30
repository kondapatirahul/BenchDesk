"""Review findings by current room."""
from ..analytics import Report, measure, validate, label, month, days, duration, age_band, schedule_band

REPORT = validate(Report(
    key='finding_room',
    title='Findings by current location',
    description='Review findings by current room.',
    source='findings',
    roles=(
        'audit',
        'admin',
    ),
    dimension='Room',
    group=lambda row,ctx: label(row.get('room')),
    date_field='created',
    include=None,
    metrics=(
        measure(
            'records',
            'Records',
            'count',
            lambda row,ctx: True,
        ),
        measure(
            'open',
            'Open records',
            'count',
            lambda row,ctx: row.get('status') == 'Open',
        ),
        measure(
            'resolved',
            'Resolved records',
            'count',
            lambda row,ctx: row.get('status') == 'Resolved',
        ),
        measure(
            'aged',
            'Open 7+ days',
            'count',
            lambda row,ctx: row.get('status')=='Open' and (days(row.get('created'),ctx['as_of']) or 0)>=7,
        ),
    ),
))
