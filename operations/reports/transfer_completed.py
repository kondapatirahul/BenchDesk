"""Review completed transfers by destination."""
from ..analytics import Report, measure, validate, label, month, days, duration, age_band, schedule_band

REPORT = validate(Report(
    key='transfer_completed',
    title='Completed relocation cycle time',
    description='Review completed transfers by destination.',
    source='transfers',
    roles=(
        'stock',
        'audit',
        'admin',
    ),
    dimension='Destination room',
    group=lambda row,ctx: label(row.get('new_room')),
    date_field='completed',
    include=lambda row,ctx: row.get('status')=='Completed',
    metrics=(
        measure(
            'records',
            'Records',
            'count',
            lambda row,ctx: True,
        ),
        measure(
            'completed',
            'Completed records',
            'count',
            lambda row,ctx: row.get('status') == 'Completed',
        ),
        measure(
            'cycle_days',
            'Mean completed days',
            'mean',
            lambda row,ctx: duration(row.get('created'),row.get('completed')),
        ),
    ),
))
