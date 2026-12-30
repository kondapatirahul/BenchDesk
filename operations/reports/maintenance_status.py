"""Track preventive service plans."""
from ..analytics import Report, measure, validate, label, month, days, duration, age_band, schedule_band

REPORT = validate(Report(
    key='maintenance_status',
    title='Preventive service lifecycle',
    description='Track preventive service plans.',
    source='maintenance',
    roles=(
        'stock',
        'tech',
        'audit',
        'admin',
    ),
    dimension='Status',
    group=lambda row,ctx: label(row.get('status')),
    date_field='due_on',
    include=None,
    metrics=(
        measure(
            'records',
            'Records',
            'count',
            lambda row,ctx: True,
        ),
        measure(
            'scheduled',
            'Scheduled records',
            'count',
            lambda row,ctx: row.get('status') == 'Scheduled',
        ),
        measure(
            'progress',
            'In progress records',
            'count',
            lambda row,ctx: row.get('status') == 'In progress',
        ),
        measure(
            'completed',
            'Completed records',
            'count',
            lambda row,ctx: row.get('status') == 'Completed',
        ),
        measure(
            'cancelled',
            'Cancelled records',
            'count',
            lambda row,ctx: row.get('status') == 'Cancelled',
        ),
    ),
))
