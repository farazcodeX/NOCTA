import { useNavigate } from 'react-router-dom';
import { SearchField } from '../../components/Fields';
export function CatalogSearchEntry({ presentation }) {
  const navigate = useNavigate();
  if (presentation)
    return <SearchField disabled label="Search — design sample" />;
  return (
    <form
      className="headbar-search"
      role="search"
      onSubmit={(event) => {
        event.preventDefault();
        const q = new FormData(event.currentTarget).get('q');
        navigate(`/search?q=${encodeURIComponent(q)}`);
      }}
    >
      <SearchField
        label="Search music"
        name="q"
        maxLength={200}
        enterKeyHint="search"
      />
    </form>
  );
}
