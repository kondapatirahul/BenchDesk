"""Plan follow-up for currently open loans."""
from ..analytics import Report, measure, validate, label, month, days, duration, age_band, schedule_band

REPORT = validate(Report(
    key='loan_due_window',
    title='Open loan due windows',
    description='Plan follow-up for currently open loans.',
    source='loans',
    roles=(
        'member',
        'staff',
        'audit',
        'admin',
    ),
    dimension='Due window',
    group=lambda row,ctx: schedule_band(row.get('due'),ctx['as_of']),
    date_field='due',
    include=lambda row,ctx: row.get('status')=='Open',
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
            'overdue',
            'Open overdue',
            'count',
            lambda row,ctx: row.get('status')=='Open' and schedule_band(row.get('due'),ctx['as_of'])=='Past date',
        ),
        measure(
            'renewed',
            'Renewed loans',
            'count',
            lambda row,ctx: row.get('renewed')==1,
        ),
    ),
))
