"""Compare request cohorts and current status."""
from ..analytics import Report, measure, validate, label, month, days, duration, age_band, schedule_band

REPORT = validate(Report(
    key='procurement_month',
    title='Procurement intake trend',
    description='Compare request cohorts and current status.',
    source='procurement',
    roles=(
        'stock',
        'admin',
        'audit',
    ),
    dimension='Creation month',
    group=lambda row,ctx: month(row.get('created')),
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
            'pending',
            'Pending records',
            'count',
            lambda row,ctx: row.get('status') == 'Pending',
        ),
        measure(
            'approved',
            'Approved records',
            'count',
            lambda row,ctx: row.get('status') == 'Approved',
        ),
        measure(
            'received',
            'Received records',
            'count',
            lambda row,ctx: row.get('status') == 'Received',
        ),
        measure(
            'received_rate',
            'Received (%)',
            'rate',
            lambda row,ctx: row.get('status') == 'Received',
        ),
    ),
))
