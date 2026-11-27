export function deferred(load, name = 'default', props) {
  return async () => {
    const Page = (await load())[name];
    return { Component: props ? () => <Page {...props} /> : Page };
  };
}
