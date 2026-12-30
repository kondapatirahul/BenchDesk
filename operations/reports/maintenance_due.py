"""Plan outstanding service by due window."""
from ..analytics import Report, measure, validate, label, month, days, duration, age_band, schedule_band

REPORT = validate(Report(
    key='maintenance_due',
    title='Open maintenance due windows',
    description='Plan outstanding service by due window.',
    source='maintenance',
    roles=(
        'stock',
        'tech',
        'audit',
        'admin',
    ),
    dimension='Service due window',
    group=lambda row,ctx: schedule_band(row.get('due_on'),ctx['as_of']),
    date_field='due_on',
    include=lambda row,ctx: row.get('status') in ('Scheduled','In progress'),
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
            'overdue',
            'Open overdue',
            'count',
            lambda row,ctx: row.get('status') in ('Scheduled','In progress') and schedule_band(row.get('due_on'),ctx['as_of'])=='Past date',
        ),
        measure(
            'high',
            'High priority',
            'count',
            lambda row,ctx: row.get('priority')=='High',
        ),
    ),
))
