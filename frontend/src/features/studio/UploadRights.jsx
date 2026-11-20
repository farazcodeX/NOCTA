import { Field } from '../../components/Fields';

const composition = [
  ['original_work', 'Original work'],
  ['written_permission', 'Written permission'],
  ['creative_commons', 'Creative Commons'],
  ['public_domain', 'Public domain'],
  ['other', 'Other'],
];
const master = [
  ['original_recording', 'Original recording'],
  ['written_permission', 'Written permission'],
  ['other', 'Other'],
];
const acknowledgements = [
  [
    'performer_clearance_acknowledged',
    'I have considered performer clearance.',
  ],
  ['producer_clearance_acknowledged', 'I have considered producer clearance.'],
  [
    'third_party_material_acknowledged',
    'I have considered samples and other third-party material.',
  ],
];
const details = [
  ['attribution', 'Attribution', 2000],
  ['rights_holder', 'Rights holder', 200],
  ['license_name', 'License name', 200],
  ['license_version', 'License version', 80],
  ['license_url', 'License URL', 1000, 'url'],
  ['source_url', 'Source URL', 1000, 'url'],
  ['expires_on', 'Expiry date', undefined, 'date'],
];

export function UploadRights({ policy, busy }) {
  return (
    <fieldset disabled={busy} className="column studio-rights">
      <legend>Rights declaration</legend>
      <Basis
        name="composition_basis"
        label="Composition rights basis"
        options={composition}
      />
      <Basis
        name="master_basis"
        label="Master recording rights basis"
        options={master}
      />
      <Basis
        name="artwork_basis"
        label="Artwork rights basis"
        options={[['none', 'No artwork'], ...composition]}
      />
      <details>
        <summary>Attribution, licensing and expiry</summary>
        {details.map(([name, label, maxLength, type]) => (
          <Field key={name} {...{ name, label, maxLength, type }} />
        ))}
      </details>
      {acknowledgements.map(([name, text]) => (
        <label key={name}>
          <input type="checkbox" name={name} required /> {text}
        </label>
      ))}
      <p>{policy.declaration_text}</p>
      <p>{policy.terms_text}</p>
      <label>
        <input type="checkbox" name="accepted" required /> I accept this
        declaration and terms.
      </label>
    </fieldset>
  );
}

function Basis({ name, label, options }) {
  return (
    <label className="field">
      {label}
      <select name={name} required>
        <option value="">Choose a basis</option>
        {options.map(([value, caption]) => (
          <option key={value} value={value}>
            {caption}
          </option>
        ))}
      </select>
    </label>
  );
}

export function uploadDeclaration(fields, policy) {
  return {
    policy_version: policy.version,
    accepted: fields.has('accepted'),
    answers: Object.fromEntries([
      ...[
        'composition_basis',
        'master_basis',
        'artwork_basis',
        ...details.map(([name]) => name),
      ]
        .filter((name) => fields.get(name))
        .map((name) => [name, fields.get(name)]),
      ...acknowledgements.map(([name]) => [name, fields.has(name)]),
    ]),
  };
}
