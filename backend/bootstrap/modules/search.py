from apps.search.application.public import SearchUseCase
from apps.teams.infrastructure.db.projections.search import search_projection

search_use_case = SearchUseCase(search_projection)
