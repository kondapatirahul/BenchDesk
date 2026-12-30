"""Compare requested relocation destinations."""
from ..analytics import Report, measure, validate, label, month, days, duration, age_band, schedule_band

REPORT = validate(Report(
    key='transfer_destination',
    title='Transfer destination rooms',
    description='Compare requested relocation destinations.',
    source='transfers',
    roles=(
        'stock',
        'audit',
        'admin',
    ),
    dimension='Destination room',
    group=lambda row,ctx: label(row.get('new_room')),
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
