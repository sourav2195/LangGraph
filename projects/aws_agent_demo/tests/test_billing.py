from billling.billing_tools import (list_billing_reports, download_billing_reports, get_total_cost,
                                    get_service_cost)
import json

if __name__ == "__main__":

    print("Testing AWS Billing S3 Tool...")
    result = list_billing_reports.invoke({})
    reports = json.loads(result)
    s3_key = reports[0]["s3_key"]
    print(f"\nSelected S3 Key: {s3_key}")
    download_result = download_billing_reports.invoke({"s3_key": s3_key})
    #print("\nBilling Reports:")
    download_data = json.loads(download_result)
    csv_path = download_data["csv_files"][0]
    bill_cost = get_total_cost.invoke({"csv_path":csv_path})
    print("\nAWS Billing Cost:")
    #print(bill_cost)

    # Get cost for all AWS services
    service_cost = get_service_cost.invoke({
    "csv_path": csv_path,
    "service_name": "AmazonS3"
    })
    print("\nAWS Service-wise Cost:")
    print(service_cost)

