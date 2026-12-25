from apps.search.application.public import SearchUseCase
from apps.teams.infrastructure.db.search_projection import search_projection

search_use_case = SearchUseCase(search_projection)
