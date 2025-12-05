from crewai import Task

class InvoiceTasks:
    def extract_task(self, agent, document_id):
        return Task(
            description=f'Extract structured data from the invoice document with ID: {document_id}.',
            expected_output='A JSON string containing the extracted invoice data and raw text.',
            agent=agent,
            context=[] # No context needed for first task
        )

    def validate_task(self, agent, extract_task):
        return Task(
            description='Validate the extracted invoice data against the vendor contract.',
            expected_output='A JSON string containing the validation results, match score, and any discrepancies.',
            agent=agent,
            context=[extract_task] # Needs output from extraction
        )

    def persist_task(self, agent, extract_task, validate_task, document_id):
        return Task(
            description=f'Save the invoice data and validation results to the database for document ID: {document_id}.',
            expected_output='A JSON string confirming the invoice ID and status PENDING_ACCURACY.',
            agent=agent,
            context=[extract_task, validate_task]
        )

    def export_task(self, agent, invoice_id):
        return Task(
            description=f'Create the final export record for invoice ID: {invoice_id}.',
            expected_output='A JSON string confirming the export creation.',
            agent=agent,
            context=[]
        )
