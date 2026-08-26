import json




def get_counterparty() :
      
    with open("counterparties.json", "r") as f:
        data = json.load(f)  

    return json.dumps({'found': True, 'counterparties': data})


print(get_counterparty())