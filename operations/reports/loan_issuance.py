"""Group loans by checkout month."""
from ..analytics import Report, measure, validate, label, month, days, duration, age_band, schedule_band

REPORT = validate(Report(
    key='loan_issuance',
    title='Loan issuance cohorts',
    description='Group loans by checkout month.',
    source='loans',
    roles=(
        'member',
        'staff',
        'audit',
        'admin',
    ),
    dimension='Issue month',
    group=lambda row,ctx: month(row.get('issued')),
    date_field='issued',
    include=None,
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
            'returned',
            'Returned records',
            'count',
            lambda row,ctx: row.get('status') == 'Returned',
        ),
        measure(
            'renewed',
            'Renewed loans',
            'count',
            lambda row,ctx: row.get('renewed')==1,
        ),
        measure(
            'kit',
            'Kit-linked loans',
            'count',
            lambda row,ctx: row.get('kit')==1,
        ),
    ),
))
