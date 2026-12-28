from apps.audit.application.public import CorrectionWriter
from apps.audit.infrastructure.db.repository.corrections import DjangoCorrectionWriter

correction_writer: CorrectionWriter = DjangoCorrectionWriter()
