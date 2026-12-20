WITH RECURSIVE wave(id, depth, via) AS (
    -- Слой 0. У начальной вершины нет предшественника.
    SELECT id, 0, NULL FROM contacts WHERE id = :start

    UNION

    -- Перейти на другой конец ребра, исключая немедленный возврат.
    SELECT CASE WHEN l.a = w.id THEN l.b ELSE l.a END,
           w.depth + 1,
           w.id
    FROM wave AS w
    JOIN links AS l ON l.a = w.id OR l.b = w.id
    WHERE w.depth < :max_depth
      AND l.a IS NOT w.via AND l.b IS NOT w.via
    -- В очереди сначала меньшая глубина, затем id и предшественник.
    ORDER BY 2, 1, 3
)
SELECT id, depth, via FROM wave
