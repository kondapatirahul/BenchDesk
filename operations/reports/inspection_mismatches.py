"""Review inspections where observed room was different."""
from ..analytics import Report, measure, validate, label, month, days, duration, age_band, schedule_band

REPORT = validate(Report(
    key='inspection_mismatches',
    title='Room mismatches by category',
    description='Review inspections where observed room was different.',
    source='inspections',
    roles=(
        'stock',
        'audit',
        'admin',
    ),
    dimension='Category',
    group=lambda row,ctx: label(row.get('category')),
    date_field='inspected',
    include=lambda row,ctx: row.get('status')=='Mismatch',
    metrics=(
        measure(
            'records',
            'Records',
            'count',
            lambda row,ctx: True,
        ),
        measure(
            'mismatch',
            'Mismatch records',
            'count',
            lambda row,ctx: row.get('status') == 'Mismatch',
        ),
    ),
))
