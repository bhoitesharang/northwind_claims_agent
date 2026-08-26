import pandas as pd
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity
import json

from dotenv import load_dotenv
from openai import OpenAI
import os


claims = pd.read_csv("data/data.csv")
policies = pd.read_csv("data/data_policy.csv")


#print("CLAIMS:")
#print(claims)

#print("\nPOLICIES:")
#print(policies)

#print(claims.columns)
#print(claims.iloc[0])


#Simple RAG
def retrieve_policy(claim_text, policies_df, top_k=3):
    policy_documents=(
        policies['title'].fillna("")+" "+policies['category'].fillna("")+" "+policies['policy_text'].fillna("")
    )

    vectorizer=TfidfVectorizer(stop_words='english')

    policy_vetors=vectorizer.fit_transform(policy_documents)
    claim_vector=vectorizer.transform([claim_text])

    similarities=cosine_similarity(claim_vector, policy_vetors)[0]
    top_indices=similarities.argsort()[::-1][:top_k]
    result = policies.iloc[top_indices].copy()

    result["score"] = similarities[top_indices]

    return result


#claim = claims.iloc[0]

#relevant_policies = retrieve_policy(
#    claim["claim_text"],
#    policies
#)

#print("\nCLAIM:")
#print(claim["claim_text"])

#print("\nRETRIEVED POLICIES:")

#print(
 #   relevant_policies[
  #      ["id", "title", "score"]
  #  ]
#)


#OPEN AI API CALL

load_dotenv()

client=OpenAI(api_key=os.getenv("OPENAI_API_KEY"))

MODEL=os.getenv("OPENAI_MODEL", "gpt-5.6")

#Claim Schema

CLAIM_SCHEMA={
    "type": "object",
    "properties": {
        "claim_type": {"type": "string",
        "enum":["standard_return",
                "defective_warranty",
                "shipping_damage",
                "wrong_item",
                "size_exchange",
                "unknown"]
    },
    "requested_resolution":{
        "type": "string",
        "enum":[
            "refund",
            "replacement",
            "exchange",
            "return",
            "unknown"
        ]
    },
    "photo_mentioned":{
        "type": "boolean"
   },
   "tags_attached":{
       "type":["boolean","null"]
   },
   "unused_unworn":{
       "type":["boolean","null"]
   },
   "final_sale_or_clearance_mentioned": {
            "type": "boolean"
    },
    "manufacturing_defect_claimed": {
            "type": "boolean"
    },
    "summary": {
            "type": "string"
    },
    "confidence": {
            "type": "number"
    }
},

"required":[
    "claim_type",
        "requested_resolution",
        "photo_mentioned",
        "tags_attached",
        "unused_unworn",
        "final_sale_or_clearance_mentioned",
        "manufacturing_defect_claimed",
        "summary",
        "confidence"
],
   "additionalProperties": False
}

#AI CLAIM ANBALYSIS FUNCTION
def analyse_claim_with_ai(claim, relevant_policies):
    policy_text=""

    for _, policy in relevant_policies.iterrows():
        policy_text+= f"""
        Policy ID:{policy['id']}
        title:{policy['title']}
        Policy:{policy['policy_text']}"""

        prompt=f"""
    You are the claim intake agent for Northwind Outdoor Gear.

    Your job is to UNDERSTAND the claim.

    You must NOT decide whether it should be auto-approved.

    Customer claim: 
    {claim['claim_text']}
    Relevant Northwind policies:

    {policy_text}   

    Structured system data:
    Item value:
    ${claim['item_value_usd']}

    Days since delivery:
    {claim['days_since_delivery']}

    Previous claims in 90 days:
    {claim['prior_claims_90d']}

    Rules:

    - Do not invent information.
    - If something isn't stated, use null where allowed.
    - Confidence is confidence in understanding the claim.
    - Do NOT decide auto-approval.
    """
    response=client.responses.create(
        model=MODEL,
        input=prompt,
        text=
        {
           "format": {

                "type": "json_schema",

                "name": "claim_analysis",

                "strict": True,

                "schema": CLAIM_SCHEMA
            }
        } 
    )
    return json.loads(
        response.output_text
    )



#BUILD Guardails

def apply_guardrails(
    claim,
    analysis
):

    value = float(
        claim["item_value_usd"]
    )

    prior_claims = int(
        claim["prior_claims_90d"]
    )

    days = int(
        claim["days_since_delivery"]
    )

    claim_type = analysis["claim_type"]


    # -------------------------
    # HARD GUARDRAIL 1
    # -------------------------

    if value >= 150:

        return {
            "route": "HUMAN_REVIEW",
            "reason":
                "Item value is $150 or more"
        }


    # -------------------------
    # HARD GUARDRAIL 2
    # -------------------------

    if prior_claims > 3:

        return {
            "route": "HUMAN_REVIEW",
            "reason":
                "More than 3 claims in 90 days"
        }


    # -------------------------
    # LOW AI CONFIDENCE
    # -------------------------

    if analysis["confidence"] < 0.80:

        return {
            "route": "HUMAN_REVIEW",
            "reason":
                "Low AI confidence"
        }


    # -------------------------
    # SHIPPING DAMAGE
    # -------------------------

    if claim_type == "shipping_damage":

        if days > 1:

            return {
                "route": "HUMAN_REVIEW",
                "reason":
                    "48-hour shipping window uncertain/exceeded"
            }

        if not analysis["photo_mentioned"]:

            return {
                "route": "REQUEST_INFO",
                "reason":
                    "Shipping damage requires photo"
            }


    # -------------------------
    # WARRANTY
    # -------------------------

    if claim_type == "defective_warranty":

        if (
            value >= 75
            and
            not analysis["photo_mentioned"]
        ):

            return {
                "route": "REQUEST_INFO",
                "reason":
                    "Warranty claims $75+ require photo"
            }


    # -------------------------
    # SIZE EXCHANGE
    # -------------------------

    if claim_type == "size_exchange":

        if days > 45:

            return {
                "route": "HUMAN_REVIEW",
                "reason":
                    "Outside 45-day exchange window"
            }

        if analysis["tags_attached"] is not True:

            return {
                "route": "REQUEST_INFO",
                "reason":
                    "Need confirmation original tags are attached"
            }

        if analysis["unused_unworn"] is not True:

            return {
                "route": "REQUEST_INFO",
                "reason":
                    "Need confirmation item is unworn"
            }


    # -------------------------
    # STANDARD RETURN
    # -------------------------

    if claim_type == "standard_return":

        if days > 30:

            return {
                "route": "HUMAN_REVIEW",
                "reason":
                    "Outside standard return window"
            }


    # -------------------------
    # UNKNOWN
    # -------------------------

    if claim_type == "unknown":

        return {
            "route": "HUMAN_REVIEW",
            "reason":
                "Claim type ambiguous"
        }


    # -------------------------
    # ONLY NOW MAY WE AUTO-APPROVE
    # -------------------------

    return {
        "route": "AUTO_APPROVE",
        "reason":
            "All automated approval gates passed"
    }



#TEST AI CLASSIFICATION

claim = claims.iloc[2]

relevant_policies = retrieve_policy(
    claim["claim_text"],
    policies
)

analysis = analyse_claim_with_ai(
    claim,
    relevant_policies
)

decision = apply_guardrails(
    claim,
    analysis
)

print("\nCLAIM:")
print(claim["claim_text"])

print("\nAI ANALYSIS:")
print(
    json.dumps(
        analysis,
        indent=2
    )
)

print("\nFINAL DECISION:")
print(decision)