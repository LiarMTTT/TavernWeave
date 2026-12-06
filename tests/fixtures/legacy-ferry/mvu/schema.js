const helper = await import('https://cdn.jsdelivr.net/gh/StageDog/tavern_resource@a796a5da2cc5993182d2ed44ddefac156e11af1c/dist/util/mvu_zod.js')
  .catch(() => import('https://testingcf.jsdelivr.net/gh/StageDog/tavern_resource@a796a5da2cc5993182d2ed44ddefac156e11af1c/dist/util/mvu_zod.js'));
const schema = z.object({
  hasTicket: z.boolean(),
});
$(() => helper.registerMvuSchema(schema));
