function FamilyMembersTable({ members }) {
  if (!members || members.length === 0) return null;

  return (
    <div className="mt-3 bg-white rounded-lg border border-gray-200 overflow-hidden">
      <div className="px-3 py-2 bg-gray-50 border-b border-gray-200">
        <h4 className="text-sm font-medium text-gray-700">Family Members</h4>
      </div>
      <div className="divide-y divide-gray-100">
        {members.map((member, idx) => (
          <div key={idx} className="px-3 py-2 flex items-center justify-between">
            <div>
              <span className="font-medium text-gray-900">{member.name}</span>
              <span className="ml-2 text-sm text-gray-500">
                {member.age} yrs, {member.gender}
              </span>
            </div>
            <span className="text-xs px-2 py-1 rounded-full bg-primary-orange/10 text-primary-orange">
              {member.relationship}
            </span>
          </div>
        ))}
      </div>
    </div>
  );
}

export default FamilyMembersTable;
