-- dbo.ProductCategory.CategoryID is the PK; ParentID is an optional self-FK.
-- catalog_seed.sql creates 1 茶饮 > (2 奶茶系列, 3 纯茶系列, 4 果茶系列 > 5 鲜果茶).
-- Depth is relative to each requested root; a leaf returns itself at depth zero.
SELECT * FROM app.CategoryDescendants(1) ORDER BY Depth,CategoryID OPTION(MAXRECURSION 32);
SELECT * FROM app.CategoryDescendants(4) ORDER BY Depth,CategoryID OPTION(MAXRECURSION 32);
SELECT * FROM app.CategoryDescendants(5) ORDER BY Depth,CategoryID OPTION(MAXRECURSION 32);
SELECT * FROM app.CategoryDescendants(9999) ORDER BY Depth,CategoryID OPTION(MAXRECURSION 32);
