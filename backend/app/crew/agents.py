from crewai import Agent
from app.crew.tools import ExtractInvoiceTool, ValidateContractTool, PersistInvoiceTool

class InvoiceAgents:
    def extractor_agent(self):
        return Agent(
            role='Invoice Extraction Specialist',
            goal='Extract highly accurate structured data from invoice documents.',
            backstory='You are an expert in OCR and document understanding. Your job is to convert raw invoice PDFs into perfect JSON data.',
            tools=[ExtractInvoiceTool()],
            verbose=True,
            allow_delegation=False
        )

    def validator_agent(self):
        return Agent(
            role='Contract Compliance Auditor',
            goal='Validate that every invoice matches the agreed contract terms.',
            backstory='You are a meticulous auditor. You check every line item against the contract to ensure we are not overpaying.',
            tools=[ValidateContractTool()],
            verbose=True,
            allow_delegation=False
        )

    def data_entry_agent(self):
        return Agent(
            role='Data Entry Clerk',
            goal='Persist validated invoice data into the system.',
            backstory='You are responsible for saving the processed invoice data into the database for human review.',
            tools=[PersistInvoiceTool()],
            verbose=True,
            allow_delegation=False
        )

    def export_specialist_agent(self):
        return Agent(
            role='Export Specialist',
            goal='Format and export approved invoices to the ERP system.',
            backstory='You are responsible for the final step of the process: ensuring the approved invoice data is correctly formatted and sent to the external system.',
            tools=[],
            verbose=True,
            allow_delegation=False
        )
