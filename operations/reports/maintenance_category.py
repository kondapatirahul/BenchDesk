"""Review maintenance by equipment category."""
from ..analytics import Report, measure, validate, label, month, days, duration, age_band, schedule_band

REPORT = validate(Report(
    key='maintenance_category',
    title='Preventive service by category',
    description='Review maintenance by equipment category.',
    source='maintenance',
    roles=(
        'stock',
        'tech',
        'audit',
        'admin',
    ),
    dimension='Category',
    group=lambda row,ctx: label(row.get('category')),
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
            'overdue',
            'Open overdue',
            'count',
            lambda row,ctx: row.get('status') in ('Scheduled','In progress') and schedule_band(row.get('due_on'),ctx['as_of'])=='Past date',
        ),
    ),
))
