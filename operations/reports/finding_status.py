"""Review audit findings and corrective action status."""
from ..analytics import Report, measure, validate, label, month, days, duration, age_band, schedule_band

REPORT = validate(Report(
    key='finding_status',
    title='Audit finding lifecycle',
    description='Review audit findings and corrective action status.',
    source='findings',
    roles=(
        'audit',
        'admin',
    ),
    dimension='Status',
    group=lambda row,ctx: label(row.get('status')),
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
            'open',
            'Open records',
            'count',
            lambda row,ctx: row.get('status') == 'Open',
        ),
        measure(
            'resolved',
            'Resolved records',
            'count',
            lambda row,ctx: row.get('status') == 'Resolved',
        ),
        measure(
            'aged',
            'Open 7+ days',
            'count',
            lambda row,ctx: row.get('status')=='Open' and (days(row.get('created'),ctx['as_of']) or 0)>=7,
        ),
    ),
))
