"""Review overdue open loans only."""
from ..analytics import Report, measure, validate, label, month, days, duration, age_band, schedule_band

REPORT = validate(Report(
    key='loan_overdue',
    title='Overdue loans by category',
    description='Review overdue open loans only.',
    source='loans',
    roles=(
        'member',
        'staff',
        'audit',
        'admin',
    ),
    dimension='Category',
    group=lambda row,ctx: label(row.get('category')),
    date_field='due',
    include=lambda row,ctx: row.get('status')=='Open' and schedule_band(row.get('due'),ctx['as_of'])=='Past date',
    metrics=(
        measure(
            'records',
            'Records',
            'count',
            lambda row,ctx: True,
        ),
        measure(
            'overdue',
            'Open overdue',
            'count',
            lambda row,ctx: row.get('status')=='Open' and schedule_band(row.get('due'),ctx['as_of'])=='Past date',
        ),
        measure(
            'kit',
            'Kit-linked loans',
            'count',
            lambda row,ctx: row.get('kit')==1,
        ),
        measure(
            'renewed',
            'Renewed loans',
            'count',
            lambda row,ctx: row.get('renewed')==1,
        ),
    ),
))
