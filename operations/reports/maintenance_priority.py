"""Compare workload by specified priority."""
from ..analytics import Report, measure, validate, label, month, days, duration, age_band, schedule_band

REPORT = validate(Report(
    key='maintenance_priority',
    title='Maintenance priority mix',
    description='Compare workload by specified priority.',
    source='maintenance',
    roles=(
        'stock',
        'tech',
        'audit',
        'admin',
    ),
    dimension='Priority',
    group=lambda row,ctx: label(row.get('priority')),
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
            'high',
            'High priority',
            'count',
            lambda row,ctx: row.get('priority')=='High',
        ),
        measure(
            'overdue',
            'Open overdue',
            'count',
            lambda row,ctx: row.get('status') in ('Scheduled','In progress') and schedule_band(row.get('due_on'),ctx['as_of'])=='Past date',
        ),
    ),
))
