
from reportlab.pdfgen import canvas
from reportlab.lib.pagesizes import A4
import os

# PDF folder
os.makedirs("policies", exist_ok=True)

# PDF file path
pdf_path = "policies/sample_health_policy.pdf"

# Create PDF
pdf = canvas.Canvas(pdf_path, pagesize=A4)

width, height = A4

# Heading
pdf.setFont("Helvetica-Bold", 18)
pdf.drawString(50, height - 60, "SECURECARE HEALTH INSURANCE")

pdf.setFont("Helvetica-Bold", 14)
pdf.drawString(50, height - 100, "HEALTH INSURANCE POLICY")

# Policy details
pdf.setFont("Helvetica", 11)

policy_details = [
    "Insurance Company: SecureCare Insurance",
    "Policy Number: SCI202600123",
    "Policy Holder: Rahul Sharma",
    "Policy Type: Individual Health Insurance",
    "Sum Insured: Rs. 500000",
    "Premium Amount: Rs. 12500",
    "Policy Start Date: 01-01-2026",
    "Policy Expiry Date: 31-12-2026",
    "Contact Number: 9876543210",
    "Email: rahul@example.com",
    "Nominee Name: Priya Sharma",
    "Hospitalization Cover: Included",
    "Room Rent Limit: Rs. 5000 per day",
    "Pre-existing Disease Waiting Period: 36 Months"
]

y_position = height - 150

for detail in policy_details:
    pdf.drawString(50, y_position, detail)
    y_position -= 30

# Footer
pdf.setFont("Helvetica-Oblique", 9)
pdf.drawString(50, 50, "This is a fictional sample policy for educational purposes.")

pdf.save()

print("Sample Insurance PDF created successfully!")
print(f"PDF Location: {pdf_path}")
