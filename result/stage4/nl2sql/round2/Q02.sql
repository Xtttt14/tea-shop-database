SELECT TOP (2) MemberID, DisplayName, Points
FROM dbo.Member
ORDER BY Points DESC, MemberID ASC;