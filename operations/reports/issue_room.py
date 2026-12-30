"""Compare currently registered equipment rooms."""
from ..analytics import Report, measure, validate, label, month, days, duration, age_band, schedule_band

REPORT = validate(Report(
    key='issue_room',
    title='Faults by current room',
    description='Compare currently registered equipment rooms.',
    source='issues',
    roles=(
        'member',
        'staff',
        'tech',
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
            'unclaimed',
            'Unclaimed records',
            'count',
            lambda row,ctx: row.get('status') == 'Unclaimed',
        ),
        measure(
            'assigned',
            'Assigned records',
            'count',
            lambda row,ctx: row.get('status') == 'Assigned',
        ),
        measure(
            'closed',
            'Closed records',
            'count',
            lambda row,ctx: row.get('status') == 'Closed',
        ),
    ),
))
