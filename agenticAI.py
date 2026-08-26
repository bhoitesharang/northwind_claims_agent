import os
import json

from dotenv import load_dotenv
from agents import Agent, Runner, set_default_openai_key


load_dotenv(override=True)
# Get OpenAI API key
api_key = os.getenv("OPENAI_API_KEY")

if not api_key:
    raise ValueError(
        "OPENAI_API_KEY was not found. "
        "Check your .env file."
    )

print("OpenAI key loaded successfully")

# Give the Agents SDK the API key
set_default_openai_key(api_key)




from agents.decorators import tool


@tool
def get_counterparty(name: str) -> str:
    """
    Retrieve counterparty risk information.

    Args:
        name: Exact counterparty name.
          name: Exact counterparty name.
              If the user asks about all counterparties,
              ranking counterparties, the riskiest counterparty,
              portfolio analysis, or does not specify a name,
              pass None to return ALL counterparties.
    """

    print(f"\n[TOOL CALLED] get_counterparty: {name}")

    with open("counterparties.json", "r") as f:
        data = json.load(f)

    if name is None or name.strip().lower() in [
        "",
        "all",
        "all counterparties"
    ]:
        
        print("[INFO] Returning ALL counterparties")

        return json.dumps({
            "found": True,
            "counterparties": data
        })
    counterparty = data.get(name)

    if counterparty is None:

        return json.dumps({
            "found": False,
            "message": f"Counterparty '{name}' not found."
        })

    return json.dumps({
        "found": True,
        "name": name,
        "exposure": counterparty["exposure"],
        "limit": counterparty["limit"],
        "pd": counterparty["pd"]
    })

   
    

#print(get_counterparty("ABC Hedge Fund"))

@tool
def check_limit(counterparty: str,
    exposure: float,
    limit: float)-> str:
    """
    Check whether counterparty exposure breaches its limit.

    Args:
        exposure: Current exposure in INR millions.
        limit: Approved counterparty limit in INR millions.
    """

    print("\n[TOOL CALLED] check_limit")


    difference = exposure - limit

    if difference > 0:

        return {
            "status": "BREACH",
            "breach_amount": difference,
            "utilization": round(exposure / limit, 4)
        }

    return {
        "status": "OK",
        "remaining_limit": limit - exposure,
        "utilization": round(exposure / limit, 4)
    }
#print(check_limit(120, 100))

@tool
def calculate_risk_level(exposure: float,
    limit: float,
    pd: float) -> str:
    """
    Calculate counterparty risk level using fixed Python rules.

    Args:
        exposure: Current exposure in INR millions.
        limit: Approved counterparty limit in INR millions.
        pd: Probability of default represented as decimal.
    """

    print("\n[TOOL CALLED] calculate_risk_level")

    utilization = exposure / limit

    if utilization > 1 and pd > 0.03:
        return "HIGH"

    elif utilization > 0.8 or pd > 0.05:
        return "MEDIUM"

    else:
        return "LOW"

    return json.dumps({
        "risk_level": risk_level,
        "utilization": round(utilization, 4),
        "pd": pd
    })

#print(calculate_risk_level( exposure=120,limit=100,pd=0.04))

@tool
def create_alert(counterparty:str, reason:str)-> str:
    """
    Create a risk alert file for a high-risk counterparty.

    Args:
        counterparty: Counterparty name.
        risk_level: Calculated risk level.
        reason: Reason for creating the alert.
    """

    print("\n[TOOL CALLED] create_alert")

    alert = f"""
    COUNTERPARTY RISK ALERT

    Counterparty: {counterparty}
    Reason: {reason}
    """

    with open("risk_alert.txt", "w") as file:
        file.write(alert)

    return "Alert created successfully."

# --------------------------------------------------
# 6. CREATE THE AI AGENT
# --------------------------------------------------
risk_agent = Agent(

    name="Counterparty Risk Monitoring Agent",

    instructions="""
You are a counterparty risk monitoring agent.

Your job is to investigate counterparty risk and
take the appropriate action.

When a user asks you to assess a counterparty:

STEP 1
Use get_counterparty to retrieve the counterparty data.

STEP 2
If the counterparty does not exist, stop and tell the
user that the counterparty could not be found.

STEP 3
Use check_limit to determine whether exposure breaches
the approved counterparty limit.

STEP 4
Use calculate_risk_level to calculate the risk level.

The Python result from calculate_risk_level is binding.
Never change or override the calculated risk level.

STEP 5
If risk_level is HIGH, use create_alert.

Do NOT create an alert for MEDIUM or LOW risk.

STEP 6
Provide a concise final report containing:

Counterparty:
Exposure:
Limit:
Limit status:
PD:
Risk level:
Action taken:

Never invent exposures, limits, PDs or risk levels.
Always use the tools.
""",
tools=[
        get_counterparty,
        check_limit,
        calculate_risk_level,
        create_alert
    ]
)

# --------------------------------------------------
# 7. RUN THE AGENT
# --------------------------------------------------
def main():

    print("\n=================================")
    print(" COUNTERPARTY RISK AGENT")
    print("=================================\n")

    user_request = input(
        "What would you like the agent to investigate?\n> "
    )

    result = Runner.run_sync(
        risk_agent,
        user_request
    )

    print("\n=================================")
    print(" FINAL AGENT RESPONSE")
    print("=================================\n")

    print(result.final_output)


if __name__ == "__main__":
    main()