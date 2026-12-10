from decimal import Decimal, localcontext
from .contract import valid_source_url


def estimate(economy):
    """Calculate public summary figures in Divine units from a validated snapshot."""
    with localcontext() as context:
        context.prec = 50
        regular = jackpot = unclassified = costs = Decimal(0)
        unpriced = []
        valued_categories = set()
        for row in economy["items"]:
            price = row["price"]
            if (row.get("requiresComparable") and not (price and price.get("attributes") and price.get("comparableRange"))
                    or price is None or price["unitPrice"] is None or not price["rateToDivine"]
                    or not valid_source_url(price["sourceUrl"]) or price["valuedAt"] is None):
                unpriced.append(row["label"])
                continue
            valued_categories.add(row['category'])
            value = row["quantity"] * price["unitPrice"] * price["rateToDivine"]
            if row["category"] == "regular":
                regular += value
            elif row["category"] == "jackpot":
                jackpot += value
            else:
                unclassified += value

        missing_cost_labels = []
        for row in economy["costs"]:
            allocation = row.get("allocation")
            if allocation:
                costs += Decimal(allocation["purchaseDivine"]) * allocation["sampleUses"] / allocation["totalUses"]
            elif row["amountDivine"] is None:
                missing_cost_labels.append(row["label"])
            else:
                costs += row["amountDivine"]

        duration = economy["durationHours"]
        count = economy["runCount"]
        recorded_costs = {row["id"] for row in economy["costs"]}
        complete_costs = (economy["costsComplete"] and bool(recorded_costs) and not missing_cost_labels
                          and set(economy.get("requiredCostIds", [])) <= recorded_costs)
        eligible = (
            complete_costs and economy["items"] and economy["coverage"] == "complete" and not unpriced
            and not unclassified and all(row["category"] != "unclassified" for row in economy["items"])
            and economy["basis"] in ("observed", "market_estimate", "sold")
        )
        net_regular = regular - costs if eligible else None
        net_all = regular + jackpot - costs if eligible else None

        def rate(value, divisor):
            return value / divisor if value is not None and divisor else None

        return {
            "basis": economy["basis"], "authorClaim": economy["authorClaim"],
            "failedRuns": economy.get("failedRuns"), "timingScope": economy["timingScope"], "durationHours": duration, "runCount": count,
            "completeCosts": complete_costs, "unpriced": unpriced, "unknownCosts": missing_cost_labels,
            "hasRows": bool(economy["items"] or economy["costs"]),
            "historicalRevaluation": economy.get("historicalRevaluation", False),
            "marketValued": (economy["basis"] == "market_estimate"
                             or any(row["price"] is not None for row in economy["items"])),
            "valuedAt": sorted({row["price"]["valuedAt"] for row in economy["items"]
                                if row["price"] and row["price"]["valuedAt"]}),
            "regularSubtotal": regular if "regular" in valued_categories else None,
            "jackpotSubtotal": jackpot if "jackpot" in valued_categories else None,
            "unclassifiedSubtotal": unclassified if "unclassified" in valued_categories else None,
            "knownCosts": costs if complete_costs or any(
                row.get("allocation") is not None or row["amountDivine"] is not None for row in economy["costs"]
            ) else None,
            "netRegular": net_regular, "netWithJackpot": net_all,
            "hourlyRegular": rate(net_regular, duration), "hourlyWithJackpot": rate(net_all, duration),
            "perRunRegular": rate(net_regular, count), "perRunWithJackpot": rate(net_all, count),
        }
