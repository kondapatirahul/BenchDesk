"""Compare requested relocation origins."""
from ..analytics import Report, measure, validate, label, month, days, duration, age_band, schedule_band

REPORT = validate(Report(
    key='transfer_origin',
    title='Transfer origin rooms',
    description='Compare requested relocation origins.',
    source='transfers',
    roles=(
        'stock',
        'audit',
        'admin',
    ),
    dimension='Origin room',
    group=lambda row,ctx: label(row.get('old_room')),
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
            'requested',
            'Requested records',
            'count',
            lambda row,ctx: row.get('status') == 'Requested',
        ),
        measure(
            'approved',
            'Approved records',
            'count',
            lambda row,ctx: row.get('status') == 'Approved',
        ),
        measure(
            'completed',
            'Completed records',
            'count',
            lambda row,ctx: row.get('status') == 'Completed',
        ),
    ),
))
