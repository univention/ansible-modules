#!/usr/bin/python
# -*- coding: utf-8 -*-

# Copyright: (c) 2020-2026, Univention GmbH
# Written by Lukas Zumvorde <zumvorde@univention.de>, Jan-Luca Kiok <kiok@univention.de>
# Based on univention_apps module written by Alexander Ulpts <ulpts@univention.de>

# GNU General Public License v3.0+ (see COPYING or https://www.gnu.org/licenses/gpl-3.0.txt)

ANSIBLE_METADATA = {
    'metadata_version': '1.2',
    'status': ['preview'],
    'supported_by': 'community'
}

DOCUMENTATION = r"""
---
module: univention_directory_manager

short_description: Accessing the Univention Directory Manager

description:
    - "You can create and modify Objects in the LDAP with Univention Directory Manager."

options:
    module:
        description:
            - The udm module for which objects are to be modified
        type: str
        required: True
    position:
        description:
            - The position in the tree
        type: str
        required: False
    dn:
        description:
            - The distinguished name of the LDAP object.
        type: str
        required: false
    filter:
        description:
            - A LDAP search filter to select objects.
        type: str
        required: false
    state:
        description:
            - Either 'present' for creating or modifying the objects given with
              'dn' and 'filter' or 'absent' for deleting the objects from the LDAP.
              Default is 'present'.
        type: str
        choices: [ absent, present ]
        default: present
    superordinate:
        description:
            - When creating a new object, set its superordinate to this DN.
            - Only affects newly created LDAP objects, this option is ignored for
              modifications and removals of existing entries.
        type: str
        required: False
    set_properties:
        description:
            - A list of dictionaries with the keys property and value.
            - Properties of the objects are to be set to the given values.
            - For multivalued properties of existing objects the given value(s) are added to the existing
              values (existing values are kept, nothing is removed). The value may be a single value or a
              list of values. DN values are compared case-insensitively.
            - Multivalued properties with complex entries, e.g. C(homePostalAddress), must be given as
              a list of lists, e.g. C([[street, zip, city]]), otherwise each list item is taken as a value.
            - Exception, if the value is a dictionary (e.g. localized properties) the property is
              set as a whole and replaces the existing value.
            - To replace all values of a multivalued property, unset it in the same task with
              I(unset_properties) (unsetting is done before setting) and list the new values here.
            - When creating a new object, the values are set as given.
        type: list
        required: False
    unset_properties:
        description:
            - A list of dictionaries with the key property and the optional key value.
            - The listed properties of the objects are to be unset.
            - For multivalued properties, if value is given, only this value (or these values,
              if a list) is removed and the other values are kept. Without value, all values are removed.
            - DN values are compared case-insensitively.
            - For single-valued properties value is ignored.
        type: list
        required: False

author:
    - Lukas Zumvorde
    - Jan-Luca Kiok
"""

EXAMPLES = r"""
# create a new user object
- name: create a user
  univention_directory_manager:
    module: 'users/user'
    state: 'present'
    set_properties:
      - property: 'username'
        value: 'testuser1'
      - property: 'lastname'
        value: 'testuser1'
      - property: 'password'
        value: 'mypassword'

# delete one or more objects
- name: delete a user with a search filter
  univention_directory_manager:
    module: 'users/user'
    state: 'absent'
    filter: '(uid=testuser1)'

# create an extended attribute
- name: "create an extended attribute with superordinary param and complex attributes"
  univention_directory_manager:
    module: "settings/extended_attribute"
    state: "present"
    superordinate: "cn=custom attributes,cn=univention,dc=example,dc=org"
    set_properties:
      - property: "name"
        value: "testAttribute"
      - property: "shortDescription"
        value: "This is a test attribute"
      - property: "module"
        # Multivalued properties must be provided as a list
        value: ["users/user", "groups/group"]
      - property: "translationShortDescription"
        # Complex types must be provided in their parsed tuple form, always nested inside a list
        value: [["de_DE", "Dies ist ein Test-Attribut"]]
      - property: "objectClass"
        value: "customAttributeGroups"
      - property: "ldapMapping"
        value: "customAttributeTestAttribute"

# use position to place the object in the directory tree
- name: create a user with position
  univention_directory_manager:
    module: 'users/user'
    state: 'present'
    position: 'cn=users,ou=DEMOSCHOOL,dc=t1,dc=intranet'
    set_properties:
      - property: 'username'
        value: 'testuser2'
      - property: 'lastname'
        value: 'testuser2'
      - property: 'password'
        value: 'mypassword'

# delete on very specific object
- name: delete the user with position
  univention_directory_manager:
    module: 'users/user'
    state: 'absent'
    dn: 'uid=testuser2,cn=users,ou=DEMOSCHOOL,dc=t1,dc=intranet'

# add or change specific properties
- name: modify testuser3 - add or change a property
  univention_directory_manager:
    module: 'users/user'
    state: 'present'
    filter: '(uid=testuser3)'
    set_properties:
      - property: 'firstname'
        value: 'max'

# multivalued properties: values are added to the existing ones
- name: modify testuser3 - add to groups
  univention_directory_manager:
    module: 'users/user'
    state: 'present'
    filter: '(uid=testuser3)'
    set_properties:
      - property: 'groups'
        value: 'cn=local users,cn=groups,$ldap_base'

# remove specific properties
- name: modify testuser3 - remove property
  univention_directory_manager:
    module: 'users/user'
    state: 'present'
    filter: '(uid=testuser3)'
    unset_properties:
      - property: 'firstname'

# remove a single value of a multivalued property
- name: modify testuser3 - remove from one group only
  univention_directory_manager:
    module: 'users/user'
    state: 'present'
    filter: '(uid=testuser3)'
    unset_properties:
      - property: 'groups'
        value: 'cn=local users,cn=groups,$ldap_base'
"""

RETURN = r"""
meta['changed_objects']:
    description: A list of all objects that were changed.
meta['created']:
    description: The created object and his attributes.
meta['removed']:
    description: The removed object and his attributes.
meta['modified']:
    description: The modified object and his changed attributes.
msg:
    description: A human-readable information about which objects were changed.
"""

import re  # noqa: E402
import traceback  # noqa F401

from ansible.module_utils.basic import AnsibleModule  # noqa F401
from ansible.module_utils.common.text.converters import to_native  # noqa F401

UDM_IMP_ERR = None
try:
    import univention.udm

    HAS_UDM = True
except ModuleNotFoundError:
    HAS_UDM = False
    UDM_IMP_ERR = traceback.format_exc()


class UDMAnsibleModule:
    """UDMAnsibleModule"""

    udm_api_version = 2
    udm_module = None

    _changes = dict(
        new={},
        old={},
    )
    changed_objects = []
    result = dict(
        changed=False,
        meta=dict(
            changed_objects=changed_objects,
            created={},
            removed={},
            modified={},
        ),
        msg='',
    )

    def __init__(self, module):
        # Class
        self.ansible_module = module
        self.ansible_params = module.params

    def _try_function(self, func, *args, **kwargs):
        """Execute the given function and handle exceptions"""
        try:
            func(*args, **kwargs)
        except Exception as e:
            self.result['msg'] = to_native(e)
            self.result['exception'] = traceback.format_exc()
            self.ansible_module.fail_json(**self.result)

    def _check_univention_import_errors(self):
        if not HAS_UDM:
            self.result['msg'] = "The python module 'univention.udm' is not available."
            self.result['exception'] = UDM_IMP_ERR
            self.ansible_module.fail_json(**self.result)

    def _get_udm_connection(self):
        try:
            udm_con = univention.udm.UDM.admin().version(self.udm_api_version)
        except univention.udm.exceptions.ConnectionError:
            self.result['msg'] = "Does your user have access to '/etc/ldap.secret'?"
            self.result['exception'] = traceback.format_exc()
            self.ansible_module.fail_json(**self.result)
        return udm_con

    def _get_udm_module(self, udm_con, udm_module):
        try:
            _udm_module = udm_con.get(udm_module)
        except univention.udm.exceptions.UnknownModuleType:
            self.result['msg'] = "UDM not up to date? Module '{}' not found.".format(udm_module)
            self.result['exception'] = traceback.format_exc()
            self.ansible_module.fail_json(**self.result)
        return _udm_module

    def _extract_properties_from_dn(self):
        if not self.ansible_params['dn']:
            return None
        try:
            name, position = self.ansible_params['dn'].split(',', 1)
            name = name.split('=', 1)[1]
            if not self.ansible_params['set_properties']:
                self.ansible_params['set_properties'] = []
            self.ansible_params['set_properties'].append(
                {'property': self.udm_module.meta.identifying_property, 'value': name}
            )
            self.ansible_params['position'] = position
        except IndexError:
            self.result['msg'] = 'Invalid parameter dn'
            self.ansible_module.fail_json(**self.result)

    def _get_object_by_property(self):
        try:
            for prop in self.ansible_params['set_properties']:
                if prop['property'] == self.udm_module.meta.identifying_property:
                    return self.udm_module.get_by_id(prop['value'])
            else:
                return None
        except univention.udm.exceptions.NoObject:
            return None
        except univention.udm.exceptions.MultipleObjects:
            return None
        except TypeError:
            return None

    def _get_udm_obj_by_property(self):
        obj_by_property = []
        obj = self._get_object_by_property()
        if obj:
            obj_by_property.append(obj)
        return obj_by_property

    def _get_udm_obj_by_position_and_name(self):
        if not self.ansible_params['position']:
            return []
        try:
            set_props = self.ansible_params['set_properties']
            id_prop = self.udm_module.meta.identifying_property
            id_attr = self.mapping.mapName(id_prop)
            prop = next(prop for prop in set_props if prop['property'] == id_prop)
            dn = "{}={},{}".format(id_attr, prop['value'], self.ansible_params['position'])
            obj = self.udm_module.get(dn)
            return [obj]
        except univention.udm.exceptions.NoObject:
            return []
        except univention.udm.exceptions.WrongObjectType:
            return []
        except TypeError:
            return []

    def _get_udm_obj_by_filter(self):
        obj_by_filter = []
        if self.ansible_params['filter']:
            for obj in self.udm_module.search(self.ansible_params['filter']):
                obj_by_filter.append(obj)
        return obj_by_filter

    def _get_udm_obj_by_dn(self):
        if not self.ansible_params['dn']:
            return []
        try:
            obj = self.udm_module.get(self.ansible_params['dn'])
            return [obj]
        except univention.udm.exceptions.NoObject:
            return []

    def _encoder(self, obj, prop):
        """
        :params: obj : udm_obj
        :params: prop : str
        :returns: The _encoder class for the given prop
        """
        return obj.props._encoders.get(prop)(
            property_name=prop,
            connection=self.udm_module.connection,
            api_version=self.udm_api_version,
        )

    def _decode_value(self, obj, prop, value):
        """
        :returns: the decoded value
        """
        if prop in obj.props._encoders:
            value = self._encoder(obj, prop).decode(value)
        return value

    def _encode_value(self, obj, prop, value):
        """
        :returns: the encoded value
        """
        if prop in obj.props._encoders:
            value = self._encoder(obj, prop).encode(value)
        return value

    def _set_property(self, obj, prop, value):
        self._try_function(setattr, obj.props, prop, self._decode_value(obj, prop, value))

    @staticmethod
    def _as_list(value):
        """Normalize a value to a list of lists/scalars (tuples become lists)."""
        if value is None:
            return []
        if not isinstance(value, (list, tuple)):
            value = [value]
        return [list(v) if isinstance(v, tuple) else v for v in value]

    @staticmethod
    def _compare_key(value):
        """Key to compare values. DNs are case-insensitive and ignore spaces around ',' and '='."""
        if isinstance(value, str) and re.match(r'^[\w.-]+\s*=.*,\s*[\w.-]+\s*=', value):
            return re.sub(r'\s*([,=])\s*', r'\1', value.strip()).lower()
        return value

    def _is_multivalue(self, obj, prop):
        """
        A property is multivalued if its current python value is a list.
        Properties whose encoder returns a dict (e.g. localized values like displayName) are
        no lists, so they are never merged but replaced as a whole.
        """
        try:
            return isinstance(getattr(obj.props, prop), list)
        except AttributeError:
            return False

    def _current_values(self, obj, prop):
        return self._as_list(self._encode_value(obj, prop, getattr(obj.props, prop)))

    def _merge_property(self, obj, prop, value):
        """Set a property. Multivalued properties get the new values added to the existing ones."""
        if isinstance(value, dict) or not self._is_multivalue(obj, prop):
            # dict values (e.g. localized properties) are set as a whole
            return self._set_property(obj, prop, value)
        current = self._current_values(obj, prop)
        known = [self._compare_key(val) for val in current]
        merged = list(current)
        for val in self._as_list(value):
            key = self._compare_key(val)
            if key not in known:
                merged.append(val)
                known.append(key)
        if len(merged) != len(current):
            self._set_property(obj, prop, merged)

    def _unset_property(self, obj, prop, value=None):
        """Unset a property. For multivalued properties only the given value(s) are removed, if provided."""
        if value is None or not self._is_multivalue(obj, prop):
            return self._set_property(obj, prop, None)
        current = self._current_values(obj, prop)
        remove = [self._compare_key(val) for val in self._as_list(value)]
        remaining = [val for val in current if self._compare_key(val) not in remove]
        if len(remaining) != len(current):
            self._set_property(obj, prop, remaining)

    def _get_obj_properties_list(self, obj):
        return [prop for prop in dir(obj.props) if not prop.startswith(('__', '_'))]

    def _get_obj_properties_as_dict(self, obj):
        """
        :params: obj
        :returns: dict
        """
        properties_dict = {}
        for prop in self._get_obj_properties_list(obj):
            properties_dict[prop] = self._encode_value(obj, prop, getattr(obj.props, prop))
        return properties_dict

    def _set_changes(self, obj, dn, state):
        """
        :params: obj
        :params: dn
        :params: state ['new', 'old']
        """
        self._changes[state][dn] = {}
        self._changes[state][dn]['properties'] = self._get_obj_properties_as_dict(obj)
        self._changes[state][dn]['options'] = obj.options
        self._changes[state][dn]['policies'] = obj.policies

    def _apply_policies(self, obj):
        if self.ansible_params['policies']:
            obj.policies = self.ansible_params['policies']

    def _apply_options(self, obj):
        if self.ansible_params['options']:
            obj.options = self.ansible_params['options']

    def _create_object(self):
        obj = self.udm_module.new(superordinate=self.ansible_params.get('superordinate'))
        if self.ansible_params['position']:
            obj.position = self.ansible_params['position']
        self._apply_options(obj)
        self._apply_policies(obj)
        if self.ansible_params['set_properties']:
            for attr in self.ansible_params['set_properties']:
                prop_name = attr['property']
                prop_value = attr['value']
                self._set_property(obj, prop_name, prop_value)
        if not self.ansible_module.check_mode:
            self._try_function(obj.save)
            self.changed_objects.append(obj.dn)
            self._set_changes(obj, obj.dn, 'new')

    def _modify_object(self, obj):
        self._set_changes(obj, obj.dn, 'old')
        self._apply_options(obj)
        self._apply_policies(obj)
        if self.ansible_params['unset_properties']:
            for attr in self.ansible_params['unset_properties']:
                prop_name = attr['property']
                self._unset_property(obj, prop_name, attr.get('value'))
        if self.ansible_params['set_properties']:
            for attr in self.ansible_params['set_properties']:
                prop_name = attr['property']
                prop_value = attr['value']
                self._merge_property(obj, prop_name, prop_value)
                if prop_name == 'password':
                    self._set_property(obj, 'overridePWHistory', '1')
        if not self.ansible_module.check_mode:
            self._try_function(obj.save)
            self.changed_objects.append(obj.dn)
            self._set_changes(obj, obj.dn, 'new')

    def _remove_objects(self, obj):
        self._set_changes(obj, obj.dn, 'old')
        if not self.ansible_module.check_mode:
            self._try_function(obj.delete)
            self.changed_objects.append(obj.dn)

    def _detect_changes(self):
        _old = self._changes['old']
        _new = self._changes['new']
        _diff = {}
        if _new and not _old:
            # obj created
            self.result['meta']['created'] = _new
            self.result['msg'] = 'created objects: {}'.format(' '.join(self.changed_objects))
            self.result['changed'] = True
        elif _old and not _new:
            # obj removed
            self.result['meta']['removed'] = _old
            self.result['msg'] = 'removed objects: {}'.format(' '.join(self.changed_objects))
            self.result['changed'] = True
        elif _new and _old:
            # obj modified
            for _obj in _new:
                _diff[_obj] = {}
                changed = False
                # options
                if _old[_obj]['options'] != _new[_obj]['options'] and _new[_obj]['options'] != ['default']:
                    _diff[_obj]['options'] = _new[_obj]['options']
                    changed = True
                # policies
                if _old[_obj]['policies'] != _new[_obj]['policies']:
                    _diff[_obj]['policies'] = _new[_obj]['policies']
                    changed = True
                # properties
                if _old[_obj]['properties'] != _new[_obj]['properties']:
                    _diff[_obj]['properties'] = {}
                    for prop in _new[_obj]['properties']:
                        if _old[_obj]['properties'][prop] != _new[_obj]['properties'][prop]:
                            _diff[_obj]['properties'][prop] = _new[_obj]['properties'][prop]
                            changed = True
            if changed:
                self.result['meta']['modified'] = _diff
                self.result['msg'] = 'modified objects: {}'.format(' '.join(self.changed_objects))
                self.result['changed'] = True
        if not self.result['changed']:
            self.result['msg'] = 'nothing changed'

    def run(self):
        # univention module
        self._check_univention_import_errors()
        udm_con = self._get_udm_connection()
        self.udm_module = self._get_udm_module(udm_con, self.ansible_params['module'])
        self.mapping = self.udm_module._orig_udm_module.mapping
        self._extract_properties_from_dn()
        # get udm_objects
        udm_objects = self._get_udm_obj_by_dn()
        udm_objects += self._get_udm_obj_by_position_and_name()
        udm_objects += self._get_udm_obj_by_filter()
        if len(udm_objects) == 0:
            udm_objects += self._get_udm_obj_by_property()
        udm_objects = list({obj.dn: obj for obj in udm_objects}.values())  # remove duplicates
        # State present
        if self.ansible_params['state'] == 'present':
            for obj in udm_objects:
                self._modify_object(obj)
            if not udm_objects:
                self._create_object()
        # State absent
        elif self.ansible_params['state'] == 'absent':
            for obj in udm_objects:
                self._remove_objects(obj)
        if not self.ansible_module.check_mode:
            self._detect_changes()
        self.ansible_module.exit_json(**self.result)


def run_module():
    module_args = dict(
        module=dict(
            type='str',
            required=True
        ),
        position=dict(
            type='str',
            required=False
        ),
        set_properties=dict(
            type='list',
            required=False
        ),
        unset_properties=dict(
            type='list',
            required=False
        ),
        dn=dict(
            type='str',
            required=False
        ),
        filter=dict(
            type='str',
            required=False
        ),
        state=dict(
            type='str',
            default='present',
            choices=['present', 'absent'],
            required=False
        ),
        options=dict(
            type='list',
            required=False
        ),
        policies=dict(
            type='list',
            required=False
        ),
        superordinate=dict(
            type='str',
            default=None,
            required=False
        ),
    )

    module = AnsibleModule(
        argument_spec=module_args,
        supports_check_mode=True
    )

    udm_ansible_module = UDMAnsibleModule(module)
    udm_ansible_module.run()


if __name__ == '__main__':
    run_module()
