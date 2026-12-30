"""
Cash flow forecast: weekly cash in and cash out from October 2026 through the
13-week forecast, for the Normal and Bad Harvest scenarios. Shows how low the
bank balance gets and how much emergency funding the Bad Harvest would need.

Run bad_harvest_scenario.py first; it produces the scenario file this script reads.
"""
from pathlib import Path

HERE = Path(__file__).resolve().parent   # this part's folder
ROOT = HERE.parent                       # project folder
import pandas as pd

# ==============================================================================
# CASH ASSUMPTIONS
# ==============================================================================
STARTING_CASH = 150000          # Bank balance at the start of the week of Oct 5, 2026
MINIMUM_CASH = 50000            # Buffer the business shouldn't drop below
CASH_START_WEEK = "2026-10-05"

CARD_FEE_RATE = 0.029           # Card processing: 2.9% of each sale
CARD_FEE_PER_ORDER = 0.30       # ...plus $0.30 per order
PAYOUT_DELAY_DAYS = 2           # Days before card payments reach the bank

SHIPPING_COST_PER_ORDER = 10.00  # Pick, pack and postage, billed weekly
WEEKLY_OVERHEAD = 5000          # Salaries, software and rent
ORGANIC_RATIO = 0.40            # Same traffic assumptions as bad_harvest_scenario.py
COST_PER_CLICK = 0.45

# ==============================================================================
# SUPPLIER TERMS
# ==============================================================================
# Same unit costs as bad_harvest_scenario.py. Materials are bought 4 weeks before
# the pairs sell and paid net 30 (about 4 weeks), so under normal terms each
# week's materials are paid in the week those pairs sell.
CACTEX_AND_PACKAGING_COST = 38.00
ANANATEX_BASE_COST = 14.00
LEAD_TIME_WEEKS = 4

SHORTAGE_PREPAYMENT = {
    "first_shortage_sale_week": "2026-11-02",
    "allocation_weeks": 13,
    "pairs_per_week": 600,
    "ananatex_cost": 17.50  # $14 plus the 25% price spike
}

# ==============================================================================
# LINE OF CREDIT
# ==============================================================================
# Arranged in advance and drawn only when cash would fall below the minimum;
# repaid as soon as cash is back above it
CREDIT_LINE = {
    "limit": 50000,
    "annual_interest_rate": 0.10,   # Charged weekly on the amount drawn
    "annual_unused_fee": 0.005      # Charged weekly on the undrawn part of the limit
}

ACTUALS_FILE = ROOT / "1_rolling_forecast" / "terrastride_weekly_actuals.csv"
SCENARIO_FILE = ROOT / "2_bad_harvest_scenario" / "terrastride_bad_harvest_scenario.csv"


def load_weeks(scenario):
    """Weekly orders, revenue, unit cost and ad spend: October actuals, then the scenario's forecast weeks."""
    actuals = pd.read_csv(ACTUALS_FILE)
    paid_sessions = actuals["Total_Sessions"] - (actuals["Total_Sessions"] * ORGANIC_RATIO).astype(int)
    actuals = actuals.assign(
        Period="Actual",
        Orders_Fulfilled=actuals["Orders"],
        Ananatex_Unit_Cost=ANANATEX_BASE_COST,
        Marketing_Spend=(paid_sessions * COST_PER_CLICK).round(2),
    )

    forecast = pd.read_csv(SCENARIO_FILE)
    forecast = forecast[forecast["Scenario"] == scenario]
    is_shock = forecast["Supply_Status"] == "SUPPLY SHOCK"
    forecast = forecast.assign(
        Period="Forecast",
        Ananatex_Unit_Cost=ANANATEX_BASE_COST + (SHORTAGE_PREPAYMENT["ananatex_cost"] - ANANATEX_BASE_COST) * is_shock,
    )

    columns = ["Week_Start", "Period", "Orders_Fulfilled", "Gross_Revenue", "Ananatex_Unit_Cost", "Marketing_Spend"]
    weeks = pd.concat([actuals[columns], forecast[columns]], ignore_index=True)
    weeks = weeks[weeks["Week_Start"] >= weeks["Week_Start"][weeks["Week_Start"] < CASH_START_WEEK].max()]
    return weeks.reset_index(drop=True)


def build_cash_flow(scenario, prepay_shortage=False):
    """Calculates weekly cash in, cash out and the running bank balance for one scenario."""
    weeks = load_weeks(scenario)

    # Card payouts: part of each week's sales (and its fees) lands the following week
    delayed_share = PAYOUT_DELAY_DAYS / 7
    fees = weeks["Gross_Revenue"] * CARD_FEE_RATE + weeks["Orders_Fulfilled"] * CARD_FEE_PER_ORDER
    weeks["Card_Fees"] = fees.round(2)
    weeks["Customer_Receipts"] = (weeks["Gross_Revenue"] * (1 - delayed_share)
                                  + weeks["Gross_Revenue"].shift(1) * delayed_share).round(2)
    weeks["Card_Fees_Paid"] = (fees * (1 - delayed_share) + fees.shift(1) * delayed_share).round(2)
    weeks["Cash_Receipts"] = (weeks["Customer_Receipts"] - weeks["Card_Fees_Paid"]).round(2)

    # Suppliers: paid in the week the pairs sell, unless the shortage fiber was prepaid
    in_shortage = weeks["Ananatex_Unit_Cost"] > ANANATEX_BASE_COST
    ananatex_paid_weekly = weeks["Ananatex_Unit_Cost"].where(~(in_shortage & prepay_shortage), 0)
    weeks["Supplier_Payments"] = (weeks["Orders_Fulfilled"]
                                  * (CACTEX_AND_PACKAGING_COST + ananatex_paid_weekly)).round(2)

    weeks["Ananatex_Prepayment"] = 0.0
    if prepay_shortage:
        due_week = (pd.Timestamp(SHORTAGE_PREPAYMENT["first_shortage_sale_week"])
                    - pd.Timedelta(weeks=LEAD_TIME_WEEKS)).strftime("%Y-%m-%d")
        allocation = SHORTAGE_PREPAYMENT["allocation_weeks"] * SHORTAGE_PREPAYMENT["pairs_per_week"]
        weeks.loc[weeks["Week_Start"] == due_week, "Ananatex_Prepayment"] = (
            allocation * SHORTAGE_PREPAYMENT["ananatex_cost"])

    weeks["Shipping"] = (weeks["Orders_Fulfilled"] * SHIPPING_COST_PER_ORDER).round(2)
    weeks["Overhead"] = float(WEEKLY_OVERHEAD)
    weeks["Total_Cash_Out"] = weeks[["Supplier_Payments", "Ananatex_Prepayment", "Shipping",
                                     "Marketing_Spend", "Overhead"]].sum(axis=1).round(2)

    # Accrual view for the indirect method: costs are recognized when the pairs sell
    weeks["COGS"] = (weeks["Orders_Fulfilled"]
                     * (CACTEX_AND_PACKAGING_COST + weeks["Ananatex_Unit_Cost"])).round(2)
    weeks["Net_Income"] = (weeks["Gross_Revenue"] - fees - weeks["COGS"] - weeks["Shipping"]
                           - weeks["Marketing_Spend"] - weeks["Overhead"]).round(2)
    # Card money not yet paid out at week end, and prepaid fiber not yet used
    card_receivable = (weeks["Gross_Revenue"] - fees) * delayed_share
    fiber_used = weeks["Orders_Fulfilled"] * weeks["Ananatex_Unit_Cost"] * (in_shortage & prepay_shortage)
    prepaid_inventory = (weeks["Ananatex_Prepayment"] - fiber_used).cumsum()
    weeks["Card_Receivable"] = card_receivable.round(2)
    weeks["Prepaid_Inventory"] = prepaid_inventory.round(2)
    weeks["Card_Receivable_Change"] = (card_receivable.shift(1) - card_receivable).round(2)
    weeks["Prepaid_Inventory_Change"] = (prepaid_inventory.shift(1) - prepaid_inventory).round(2)

    # The week before the window only supplies the delayed card payout; drop it
    weeks = weeks[weeks["Week_Start"] >= CASH_START_WEEK].reset_index(drop=True)
    operating_before_credit = weeks["Cash_Receipts"] - weeks["Total_Cash_Out"]
    weeks["Cash_Without_Credit_Line"] = (STARTING_CASH + operating_before_credit.cumsum()).round(2)
    weeks["Funding_Needed"] = (MINIMUM_CASH - weeks["Cash_Without_Credit_Line"]).clip(lower=0).round(2)

    # Line of credit: interest and fees are charged on the balance at the start of
    # each week, then the line is drawn or repaid to hold cash at the minimum
    cash, outstanding = float(STARTING_CASH), 0.0
    credit = {"Credit_Line_Costs": [], "Loan_Draw": [], "Loan_Repayment": [], "Loan_Balance": [], "Ending_Cash": []}
    for flow in operating_before_credit:
        costs = round((outstanding * CREDIT_LINE["annual_interest_rate"]
                       + (CREDIT_LINE["limit"] - outstanding) * CREDIT_LINE["annual_unused_fee"]) / 52, 2)
        cash = cash + flow - costs
        draw = repay = 0.0
        if cash < MINIMUM_CASH:
            draw = round(min(CREDIT_LINE["limit"] - outstanding, MINIMUM_CASH - cash), 2)
        elif outstanding > 0:
            repay = round(min(outstanding, cash - MINIMUM_CASH), 2)
        outstanding = round(outstanding + draw - repay, 2)
        cash = round(cash + draw - repay, 2)
        for key, value in zip(credit, [costs, draw, repay, outstanding, cash]):
            credit[key].append(value)
    weeks = weeks.assign(**credit)

    weeks["Total_Cash_Out"] = (weeks["Total_Cash_Out"] + weeks["Credit_Line_Costs"]).round(2)
    weeks["Net_Income"] = (weeks["Net_Income"] - weeks["Credit_Line_Costs"]).round(2)
    weeks["Net_Cash_Flow"] = (weeks["Cash_Receipts"] - weeks["Total_Cash_Out"]).round(2)
    weeks["Financing_Cash_Flow"] = (weeks["Loan_Draw"] - weeks["Loan_Repayment"]).round(2)
    weeks["Minimum_Cash"] = float(MINIMUM_CASH)
    weeks.insert(0, "Scenario", scenario)
    return weeks


# ==============================================================================
# BUILD BOTH SCENARIOS
# ==============================================================================
normal = build_cash_flow("Normal")
shock = build_cash_flow("Bad Harvest", prepay_shortage=True)

columns = ["Scenario", "Week_Start", "Period", "Orders_Fulfilled", "Gross_Revenue", "Card_Fees",
           "Customer_Receipts", "Card_Fees_Paid", "Cash_Receipts", "Supplier_Payments",
           "Ananatex_Prepayment", "Shipping", "Marketing_Spend", "Overhead", "Credit_Line_Costs",
           "Total_Cash_Out", "Net_Cash_Flow", "Loan_Draw", "Loan_Repayment", "Financing_Cash_Flow",
           "Loan_Balance", "Ending_Cash", "Minimum_Cash", "Cash_Without_Credit_Line", "Funding_Needed"]
df_cash = pd.concat([normal, shock])[columns]


def add_financing_and_summary(rows, add, cash, month, months, operating):
    """Appends the investing, financing and cash summary rows shared by both statement methods."""
    draws = [round(cash.loc[month == m, "Loan_Draw"].sum(), 2) + 0.0 for m in months]
    repayments = [round(-cash.loc[month == m, "Loan_Repayment"].sum(), 2) + 0.0 for m in months]
    financing = [round(d + r, 2) for d, r in zip(draws, repayments)]
    net_change = [round(o + f, 2) for o, f in zip(operating, financing)]

    add("Investing activities", "Net cash from investing activities", [0.0] * len(months))
    add("Financing activities", "Proceeds from line of credit", draws)
    add("Financing activities", "Repayment of line of credit", repayments)
    add("Financing activities", "Net cash from financing activities", financing)
    add("Summary", "Net change in cash", net_change)

    beginning = [round(STARTING_CASH + sum(net_change[:i]), 2) for i in range(len(months))]
    ending = [round(b + c, 2) for b, c in zip(beginning, net_change)]
    assert abs(ending[-1] - cash["Ending_Cash"].iloc[-1]) < 0.05, (ending[-1], cash["Ending_Cash"].iloc[-1])
    rows.append({"Section": "Summary", "Line_Item": "Cash at beginning of period",
                 **dict(zip(months, beginning)), "Total": STARTING_CASH})
    rows.append({"Section": "Summary", "Line_Item": "Cash at end of period",
                 **dict(zip(months, ending)), "Total": ending[-1]})

# ==============================================================================
# STATEMENT OF CASH FLOWS (DIRECT METHOD), BY MONTH
# ==============================================================================
# Each week is assigned to the month it starts in
STATEMENT_LINES = [  # (section, line item, source column, sign)
    ("Operating activities", "Cash received from customers", "Customer_Receipts", 1),
    ("Operating activities", "Card processing fees paid", "Card_Fees_Paid", -1),
    ("Operating activities", "Cash paid to suppliers", "Supplier_Payments", -1),
    ("Operating activities", "Supplier prepayment (Ananatex)", "Ananatex_Prepayment", -1),
    ("Operating activities", "Shipping and fulfillment paid", "Shipping", -1),
    ("Operating activities", "Marketing paid", "Marketing_Spend", -1),
    ("Operating activities", "Operating expenses paid", "Overhead", -1),
    ("Operating activities", "Interest and credit line fees paid", "Credit_Line_Costs", -1),
]


def build_statement(cash):
    """Summarizes weekly cash flows into a direct-method statement of cash flows by month."""
    month = pd.to_datetime(cash["Week_Start"]).dt.strftime("%b %Y")
    months = list(dict.fromkeys(month))
    rows = []

    def add(section, item, values):
        rows.append({"Section": section, "Line_Item": item, **dict(zip(months, values)),
                     "Total": round(sum(values), 2)})

    for section, item, column, sign in STATEMENT_LINES:
        add(section, item, [round(sign * cash.loc[month == m, column].sum(), 2) + 0.0 for m in months])
    operating = [round(sum(r[m] for r in rows), 2) for m in months]
    add("Operating activities", "Net cash from operating activities", operating)
    add_financing_and_summary(rows, add, cash, month, months, operating)
    return pd.DataFrame(rows).assign(Line_Order=range(1, len(rows) + 1))


df_statement = pd.concat([build_statement(df.reset_index(drop=True)).assign(Scenario=name)
                          for name, df in [("Normal", normal), ("Bad Harvest", shock)]])
df_statement = df_statement[["Scenario"] + [c for c in df_statement.columns if c != "Scenario"]]

# ==============================================================================
# STATEMENT OF CASH FLOWS (INDIRECT METHOD), BY MONTH
# ==============================================================================
# Materials are paid in the week they're used (4-week lead time, net 30), so
# inventory and accounts payable rise and fall together and offset; they aren't shown
INDIRECT_LINES = [  # (section, line item, source column)
    ("Operating activities", "Net income", "Net_Income"),
    ("Operating activities", "(Increase) decrease in card payouts receivable", "Card_Receivable_Change"),
    ("Operating activities", "(Increase) decrease in prepaid inventory", "Prepaid_Inventory_Change"),
]


def build_indirect_statement(cash):
    """Reconciles net income to operating cash flow by month (indirect method)."""
    month = pd.to_datetime(cash["Week_Start"]).dt.strftime("%b %Y")
    months = list(dict.fromkeys(month))
    rows = []

    def add(section, item, values):
        rows.append({"Section": section, "Line_Item": item, **dict(zip(months, values)),
                     "Total": round(sum(values), 2)})

    for section, item, column in INDIRECT_LINES:
        add(section, item, [round(cash.loc[month == m, column].sum(), 2) + 0.0 for m in months])
    operating = [round(sum(r[m] for r in rows), 2) for m in months]

    # Must match the direct method's operating cash flow; the receivable line
    # absorbs the cent-level rounding so both statements end on the same balance
    direct = [round(cash.loc[month == m, "Net_Cash_Flow"].sum(), 2) for m in months]
    assert all(abs(o - d) < 0.10 for o, d in zip(operating, direct)), (operating, direct)
    for m, o, d in zip(months, operating, direct):
        rows[1][m] = round(rows[1][m] + d - o, 2)
    rows[1]["Total"] = round(sum(rows[1][m] for m in months), 2)
    operating = direct

    add("Operating activities", "Net cash from operating activities", operating)
    add_financing_and_summary(rows, add, cash, month, months, operating)
    # ASC 230: the indirect method must disclose interest paid separately
    add("Supplemental disclosure", "Interest and credit line fees paid",
        [round(cash.loc[month == m, "Credit_Line_Costs"].sum(), 2) + 0.0 for m in months])
    return pd.DataFrame(rows).assign(Line_Order=range(1, len(rows) + 1))


df_indirect = pd.concat([build_indirect_statement(df.reset_index(drop=True)).assign(Scenario=name)
                         for name, df in [("Normal", normal), ("Bad Harvest", shock)]])
df_indirect = df_indirect[["Scenario"] + [c for c in df_indirect.columns if c != "Scenario"]]

# ==============================================================================
# EXPORT
# ==============================================================================
df_cash.to_csv(HERE / "terrastride_cash_flow.csv", index=False)
df_statement.to_csv(HERE / "terrastride_cash_flow_statement.csv", index=False)
df_indirect.to_csv(HERE / "terrastride_cash_flow_statement_indirect.csv", index=False)

print("Cash flow forecast saved.")
for name, df in [("Normal", normal), ("Bad Harvest", shock)]:
    low = df.loc[df["Cash_Without_Credit_Line"].idxmin()]
    print(f"{name}: lowest cash without credit line ${low['Cash_Without_Credit_Line']:,.0f} "
          f"(week of {low['Week_Start']}), funding needed ${df['Funding_Needed'].max():,.0f}")
    print(f"  with credit line: drawn ${df['Loan_Draw'].sum():,.0f}, repaid ${df['Loan_Repayment'].sum():,.0f}, "
          f"interest and fees ${df['Credit_Line_Costs'].sum():,.2f}, lowest cash ${df['Ending_Cash'].min():,.0f}, "
          f"ending cash ${df['Ending_Cash'].iloc[-1]:,.0f}")
