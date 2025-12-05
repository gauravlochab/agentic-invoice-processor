from crewai import Crew, Process
from app.crew.agents import InvoiceAgents
from app.crew.tasks import InvoiceTasks

class InvoiceIngestionCrew:
    def __init__(self, document_id: str):
        self.document_id = document_id
        self.agents = InvoiceAgents()
        self.tasks = InvoiceTasks()

    def kickoff(self):
        # Create Agents
        extractor = self.agents.extractor_agent()
        validator = self.agents.validator_agent()
        data_entry = self.agents.data_entry_agent()

        # Create Tasks
        extract_task = self.tasks.extract_task(extractor, self.document_id)
        validate_task = self.tasks.validate_task(validator, extract_task)
        persist_task = self.tasks.persist_task(data_entry, extract_task, validate_task, self.document_id)

        # Create Crew
        crew = Crew(
            agents=[extractor, validator, data_entry],
            tasks=[extract_task, validate_task, persist_task],
            process=Process.sequential,
            verbose=True
        )

        result = crew.kickoff()
        return result

class InvoiceCompletionCrew:
    def __init__(self, invoice_id: str):
        self.invoice_id = invoice_id
        self.agents = InvoiceAgents()
        self.tasks = InvoiceTasks()

    def kickoff(self):
        exporter = self.agents.export_specialist_agent()
        export_task = self.tasks.export_task(exporter, self.invoice_id)

        crew = Crew(
            agents=[exporter],
            tasks=[export_task],
            process=Process.sequential,
            verbose=True
        )

        result = crew.kickoff()
        return result
