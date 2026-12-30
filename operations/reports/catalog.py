"""Report catalog; each definition is independently tested."""
from .asset_availability import REPORT as asset_availability
from .asset_category import REPORT as asset_category
from .asset_room import REPORT as asset_room
from .asset_location_quality import REPORT as asset_location_quality
from .asset_repair_categories import REPORT as asset_repair_categories
from .loan_status import REPORT as loan_status
from .loan_category import REPORT as loan_category
from .loan_room import REPORT as loan_room
from .loan_issuance import REPORT as loan_issuance
from .loan_returns import REPORT as loan_returns
from .loan_due_window import REPORT as loan_due_window
from .loan_overdue import REPORT as loan_overdue
from .loan_kit_mix import REPORT as loan_kit_mix
from .loan_renewal import REPORT as loan_renewal
from .issue_queue import REPORT as issue_queue
from .issue_category import REPORT as issue_category
from .issue_open_age import REPORT as issue_open_age
from .issue_room import REPORT as issue_room
from .issue_closed import REPORT as issue_closed
from .issue_intake import REPORT as issue_intake
from .inspection_outcomes import REPORT as inspection_outcomes
from .inspection_category import REPORT as inspection_category
from .inspection_room import REPORT as inspection_room
from .inspection_trend import REPORT as inspection_trend
from .inspection_mismatches import REPORT as inspection_mismatches
from .procurement_status import REPORT as procurement_status
from .procurement_category import REPORT as procurement_category
from .procurement_pending import REPORT as procurement_pending
from .procurement_approved import REPORT as procurement_approved
from .procurement_month import REPORT as procurement_month
from .finding_status import REPORT as finding_status
from .finding_category import REPORT as finding_category
from .finding_room import REPORT as finding_room
from .finding_age import REPORT as finding_age
from .reservation_status import REPORT as reservation_status
from .reservation_category import REPORT as reservation_category
from .reservation_calendar import REPORT as reservation_calendar
from .reservation_due import REPORT as reservation_due
from .reservation_room import REPORT as reservation_room
from .reservation_intake import REPORT as reservation_intake
from .maintenance_status import REPORT as maintenance_status
from .maintenance_category import REPORT as maintenance_category
from .maintenance_priority import REPORT as maintenance_priority
from .maintenance_calendar import REPORT as maintenance_calendar
from .maintenance_due import REPORT as maintenance_due
from .maintenance_completed import REPORT as maintenance_completed
from .maintenance_room import REPORT as maintenance_room
from .transfer_status import REPORT as transfer_status
from .transfer_origin import REPORT as transfer_origin
from .transfer_destination import REPORT as transfer_destination
from .transfer_category import REPORT as transfer_category
from .transfer_completed import REPORT as transfer_completed
from .stocktake_status import REPORT as stocktake_status
from .stocktake_room import REPORT as stocktake_room
from .stocktake_discrepancy import REPORT as stocktake_discrepancy
from .stocktake_month import REPORT as stocktake_month
from .stocktake_open import REPORT as stocktake_open
from .supply_status import REPORT as supply_status
from .supply_unit import REPORT as supply_unit
from .supply_low import REPORT as supply_low
from .supply_request_status import REPORT as supply_request_status
from .supply_request_unit import REPORT as supply_request_unit
from .supply_request_pending import REPORT as supply_request_pending
from .supply_request_month import REPORT as supply_request_month
from .training_status import REPORT as training_status
from .training_category import REPORT as training_category
from .training_expiry import REPORT as training_expiry
from .training_intake import REPORT as training_intake
from .training_pending import REPORT as training_pending
from .movement_unit import REPORT as movement_unit
from .movement_status import REPORT as movement_status
from .movement_month import REPORT as movement_month
from .movement_receipt import REPORT as movement_receipt
from .movement_issue import REPORT as movement_issue

CATALOG = (
    asset_availability,
    asset_category,
    asset_room,
    asset_location_quality,
    asset_repair_categories,
    loan_status,
    loan_category,
    loan_room,
    loan_issuance,
    loan_returns,
    loan_due_window,
    loan_overdue,
    loan_kit_mix,
    loan_renewal,
    issue_queue,
    issue_category,
    issue_open_age,
    issue_room,
    issue_closed,
    issue_intake,
    inspection_outcomes,
    inspection_category,
    inspection_room,
    inspection_trend,
    inspection_mismatches,
    procurement_status,
    procurement_category,
    procurement_pending,
    procurement_approved,
    procurement_month,
    finding_status,
    finding_category,
    finding_room,
    finding_age,
    reservation_status,
    reservation_category,
    reservation_calendar,
    reservation_due,
    reservation_room,
    reservation_intake,
    maintenance_status,
    maintenance_category,
    maintenance_priority,
    maintenance_calendar,
    maintenance_due,
    maintenance_completed,
    maintenance_room,
    transfer_status,
    transfer_origin,
    transfer_destination,
    transfer_category,
    transfer_completed,
    stocktake_status,
    stocktake_room,
    stocktake_discrepancy,
    stocktake_month,
    stocktake_open,
    supply_status,
    supply_unit,
    supply_low,
    supply_request_status,
    supply_request_unit,
    supply_request_pending,
    supply_request_month,
    training_status,
    training_category,
    training_expiry,
    training_intake,
    training_pending,
    movement_unit,
    movement_status,
    movement_month,
    movement_receipt,
    movement_issue,
)
