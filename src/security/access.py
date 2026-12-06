"""Explicit book ACLs; unlisted books belong to the shared demo corpus."""
from pathlib import Path
from storage.local import read_json, write_json


class BookAccess:
    def __init__(self, data_dir):
        self.root = Path(data_dir)

    def allows(self, user_id, work_id):
        policy = read_json(self.root / 'library/access_policy.json', {})
        rule = policy.get('books', {}).get(work_id)
        if rule is None:
            return policy.get('default', 'shared') == 'shared'
        if not isinstance(rule, dict):
            return False
        if rule.get('visibility') == 'shared':
            return True
        groups = set(policy.get('user_groups', {}).get(user_id, []))
        return (user_id == rule.get('owner') or user_id in rule.get('users', [])
                or bool(groups.intersection(rule.get('groups', []))))

    def rule(self, work_id):
        rule = read_json(self.root / 'library/access_policy.json', {}).get('books', {}).get(work_id)
        return rule if isinstance(rule, dict) else None

    def claim(self, work_id, owner):
        """Make a newly imported manuscript visible to its owner only.

        A book that already has a rule keeps it: importing the same file again
        never takes it away from the person who shared or owns it.
        """
        policy = read_json(self.root / 'library/access_policy.json', {})
        books = policy.setdefault('books', {})
        if work_id not in books:
            books[work_id] = {'visibility': 'private', 'owner': owner, 'users': []}
            write_json(self.root / 'library/access_policy.json', policy)
        return books[work_id]

    def share(self, work_id, owner, user):
        """Let the owner of a confidential manuscript open it to a colleague."""
        policy = read_json(self.root / 'library/access_policy.json', {})
        rule = policy.get('books', {}).get(work_id)
        if not isinstance(rule, dict) or rule.get('owner') != owner:
            raise PermissionError('Seul le déposant de ce manuscrit peut le partager.')
        if user != owner and user not in rule.setdefault('users', []):
            rule['users'].append(user)
            write_json(self.root / 'library/access_policy.json', policy)
        return rule

    def require(self, user_id, work_id):
        if not self.allows(user_id, work_id):
            raise PermissionError('Accès à ce livre non autorisé.')
