"""Transparent fee estimates: known partner booking fees and optional user tax input."""
from __future__ import annotations

from .airports import AIRPORT_COUNTRIES, EUROPE

FEE_INFO="https://www.sas.no/eurobonus/partner/"
VOUCHER_INFO="https://www.sas.no/eurobonus/betalingskort/amex-kupong"


def partner_booking_fee_nok(origin: str,dest: str,cabin: str)->int|None:
    """SAS partner award fee as published effective 5 May 2026, per person per booking."""
    left=AIRPORT_COUNTRIES.get(origin.upper())
    right=AIRPORT_COUNTRIES.get(dest.upper())
    if cabin=="business" and (left is None or right is None):
        return None
    if cabin=="business" and (left not in EUROPE or right not in EUROPE):
        return 950
    if cabin=="economy":
        if left is None or right is None:
            return None
        if left in EUROPE and right in EUROPE:
            return 250
    return 450


def price_breakdown(*,points_per_person:int|None,passengers:int,
                    voucher:bool,program:str,origin:str,destination:str,
                    cabin:str,taxes_nok_per_person:int=0,
                    extra_cash_nok:int=0)->dict:
    """Calculator only. Never pretend supplied cash estimates are quotes."""
    voucher_applied=bool(voucher and passengers==2)
    paid_point_seats=1 if voucher_applied else passengers
    total_points=points_per_person*paid_point_seats if points_per_person is not None else None
    booking_fee=(partner_booking_fee_nok(origin,destination,cabin)
                 if program=="partner" else 0)
    fee_total=booking_fee*passengers if booking_fee is not None else None
    taxes_known=taxes_nok_per_person>0
    estimated_taxes=taxes_nok_per_person*passengers if taxes_known else None
    estimated_cash=(estimated_taxes+fee_total+extra_cash_nok
                   if estimated_taxes is not None and fee_total is not None else None)
    return {
        "total_points":total_points,"points_per_person":points_per_person,
        "voucher_applied_for_estimate":voucher_applied,
        "voucher_status":"manual_assumption_not_verified" if voucher_applied else "not_used",
        "booking_fee_nok_total":fee_total,
        "estimated_taxes_nok_total":estimated_taxes,
        "estimated_total_cash_nok":estimated_cash,
        "cash_currency":"NOK",
        "taxes_estimated_by_user":taxes_known,
        "cash_is_estimate":True,
        "booking_fee_source":FEE_INFO,
        "voucher_rules":VOUCHER_INFO if voucher else None,
        "caveat":"Taxes are unknown until quoted by SAS; partner fees do not include all surcharges.",
    }
